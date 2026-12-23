# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
from Df.Harness.Tdd.NarrowPytestFlagSpecification import NarrowPytestFlagSpecification
from Df.Harness.Tdd.PhpRunnerResolver import PhpRunnerResolver
from agent_tools.shell_audit import normalize_host_path
import ast
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
# @used-by :mod:`agent_tools.tdd.commands`
class CommandInspector:
	__DELETE_EXES = frozenset({'del', 'erase', 'remove-item', 'rm'})
	__DIRECT_EXES = frozenset({'bash', 'bun', 'deno', 'node', 'php', 'powershell', 'pwsh', 'ruby', 'sh', 'ts-node', 'tsx'})
	__HARNESS_SCRIPTS = frozenset({'harness.py', 'upwork_project.py'})
	__JS_RUNNERS = frozenset({'ava', 'jest', 'mocha', 'tap', 'vitest'})
	__JVM_EXES = frozenset({'gradle', 'gradlew', 'mvn', 'mvnw'})
	__NPM_EXES = frozenset({'bun', 'npm', 'pnpm', 'yarn'})
	__PHP_RUNNERS = frozenset({'codecept', 'pest', 'phpunit'})
	__PS_PATH_FLAGS = frozenset({'-filepath', '-literalpath', '-path'})
	__PS_WRITE_EXES = frozenset({'add-content', 'out-file', 'set-content'})
	__SIMPLE_RUNNERS = frozenset({'bats', 'ctest', 'invoke-pester'})
	__SKIP_TARGETS = ('$', '&', '/dev/null', 'nul', 'NUL')
	__STRIP_SUFFIXES = ('.bat', '.cmd', '.exe', '.phar')
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_tdd_cmd_event()`
	# @used-by :func:`agent_tools.tdd.commands.classify_test_command()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__is_real_cmd_failure()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__is_std_runner()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__scope_is_ordinary_full()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.build_command_event()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__emit_fallback_receipt()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_classifier_commands_and_lexers()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_classifier_command_inspector_and_lexers()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_build_ps1_with_colon_skip_tests_variants_is_not_classified_as_test()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_build_ps1_with_skip_tests_is_not_classified_as_test()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_build_ps1_without_skip_tests_is_full_suite()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_non_executing_powershell_commands_mentioning_build_ps1_are_rejected()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_php_inline_or_non_runner_scripts_stay_unmatched()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_php_wrapper_phpunit_directory_is_full_suite()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_command_inspector_and_service_exempt_with_cpython_x_and_w_flags()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_command_inspector_classifies_worktree_land_variants()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_01_narrow_pytest_flag_specification_and_command_inspector_reject_filters_and_subdirs()`
	def __init__(self, cmd: str, *, scope_root: Path | None=None, unique_fn=None) -> None:
		self.__cmd, self.__scope_root, self.__unique_fn = (cmd, scope_root, unique_fn)
	# @used-by :meth:`CommandInspector.__embedded_targets()`
	# @used-by :meth:`CommandInspector.__extract_inv_write_targets()`
	@staticmethod
	def __ast_write_paths(code: str) -> list[str]:
		r: list[str] = []
		try:
			tree = ast.parse(code)
		except SyntaxError:
			tree = None
		if None is not tree:
			pvars: dict[str, str] = {}
			for node in ast.walk(tree):
				if isinstance(node, ast.Assign) and 1 == len(node.targets) and isinstance(node.targets[0], ast.Name):
					if None is not (pval := CommandInspector.__path_lit(node.value)):
						pvars[node.targets[0].id] = pval
				elif isinstance(node, ast.Call) and None is not (tgt := CommandInspector.__call_write_target(node, pvars)):
					r.append(tgt)
		return r
	# @used-by :meth:`CommandInspector.__ast_write_paths()`
	@staticmethod
	def __call_write_target(node: ast.Call, pvars: dict[str, str]) -> str | None:
		fn, r = (node.func, None)
		if isinstance(fn, ast.Name) and 'open' == fn.id and CommandInspector.__open_is_write(node):
			if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
				r = node.args[0].value
		elif isinstance(fn, ast.Attribute) and fn.attr in ('write_bytes', 'write_text'):
			r = pvars.get(fn.value.id) if isinstance(fn.value, ast.Name) else CommandInspector.__path_lit(fn.value)
		return r
	# @used-by :meth:`CommandInspector.__scan_invocations()`
	@staticmethod
	def __classify_inv(inv: ParsedInvocation) -> tuple[bool, bool, bool]:
		if inv.is_non_exec:
			r = (False, False, False)
		elif CommandInspector.__is_harness_script(inv) and bool(inv.args) and 'worktree-land' == inv.args[0].lower() and ('--no-tests' not in inv.args[1:]):
			r = (False, False, True)
		else:
			r = (False, False, False)
			# 2026-12-13 "Recognize PowerShell build.ps1 test runs in CommandInspector": https://github.com/dmitry-ai/harness/issues/711
			for fn in (CommandInspector.__match_harness_run_tests, CommandInspector.__match_py_runner, CommandInspector.__match_js_runner, CommandInspector.__match_go_cargo, CommandInspector.__match_other_runner, CommandInspector.__match_ps_build_runner, CommandInspector.__match_direct_script):
				if None is not (hit := fn(inv)):
					r = (True, hit, False)
					break
		return r
	# @used-by :meth:`CommandInspector.shell_write_targets()`
	@staticmethod
	def __collect_write_matches(cmd: str) -> list[str]:
		return [t for inv in CommandParser.parse_all(cmd) for t in CommandInspector.__extract_inv_write_targets(inv) if t and (not t.startswith(CommandInspector.__SKIP_TARGETS))]
	# @used-by :meth:`CommandInspector.__extract_inv_write_targets()`
	@staticmethod
	def __embedded_targets(inv: ParsedInvocation) -> list[str]:
		out: list[str] = []
		for tok in inv.tokens:
			if tok.kind in ('here_string', 'heredoc'):
				out.extend(CommandInspector.__ast_write_paths(tok.value))
		low = inv.raw_segment.lower()
		pos = low.find('[system.io.file]::writeall')
		if -1 != pos and -1 != (lp := inv.raw_segment.find('(', pos)):
			words = [t.value.rstrip(',') for t in ShellLexer(inv.raw_segment[lp + 1:]).tokenize() if 'word' == t.kind]
			out.extend(words[:1])
		return out
	# @used-by :meth:`CommandInspector.__collect_write_matches()`
	@staticmethod
	def __extract_inv_write_targets(inv: ParsedInvocation) -> list[str]:
		r = [tgt for op, tgt in inv.redirects if '>' in op and op not in ('1>&2', '2>&1') and tgt]
		exe = CommandInspector.__norm_exe(inv.raw_executable)
		if exe in CommandInspector.__PS_WRITE_EXES:
			r.extend(CommandInspector.__ps_cmdlet_targets(inv.args))
		elif inv.is_python and 'inline_code' == inv.python_target_kind:
			r.extend(CommandInspector.__ast_write_paths(inv.python_target))
		elif exe in ('copy-item', 'cp', 'move-item', 'mv', 'sed', 'tee'):
			r.extend(CommandInspector.__shell_tool_targets(exe, inv.args))
		r.extend(CommandInspector.__embedded_targets(inv))
		return r
	# @used-by :meth:`CommandInspector.__match_harness_run_tests()`
	@staticmethod
	def __extract_pattern(args: tuple[str, ...]) -> str | None:
		return next((args[i + 1] if t in ('-p', '--pattern') else t.split('=', 1)[1] for i, t in enumerate(args) if (t in ('-p', '--pattern') and i + 1 < len(args)) or t.startswith(('-p=', '--pattern='))), None)
	# @used-by :meth:`CommandInspector.__match_go_cargo()`
	# @used-by :meth:`CommandInspector.__match_harness_run_tests()`
	# @used-by :meth:`CommandInspector.__match_js_runner()`
	# @used-by :meth:`CommandInspector.__match_other_runner()`
	@staticmethod
	def __has_flag(args: tuple[str, ...], flags: tuple[str, ...]) -> bool:
		return any((a == fl or a.startswith(fl + '=') for a in args for fl in flags))
	# @used-by :meth:`CommandInspector.__match_direct_script()`
	# @used-by :meth:`CommandInspector.__match_js_runner()`
	# @used-by :meth:`CommandInspector.__match_other_runner()`
	# @used-by :meth:`CommandInspector.single_test_file_in_args()`
	@staticmethod
	def __has_single_test(args: tuple[str, ...]) -> bool:
		return any((CommandInspector.__is_cmd_path(t) and '*' not in t and '?' not in t and CodeClassifier.is_test_file(t.split('::', 1)[0]) for t in args))
	# @used-by :meth:`CommandInspector.__has_single_test()`
	# @used-by :meth:`CommandInspector.__iter_delete_paths()`
	# @used-by :meth:`CommandInspector.__scan_invocations()`
	# @used-by :meth:`CommandInspector.extract_cmd_paths()`
	@staticmethod
	def __is_cmd_path(tok: str) -> bool:
		return bool(tok) and (not tok.startswith('-')) and ('/' in tok or '\\' in tok or Path(tok.split('::', 1)[0]).suffix.lower() in CodeClassifier.SOFTWARE_CODE_SUFFIXES)
	# @used-by :meth:`CommandInspector.__classify_inv()`
	# @used-by :meth:`CommandInspector.__match_harness_run_tests()`
	@staticmethod
	def __is_harness_script(inv: ParsedInvocation) -> bool:
		tgt = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else ('' if inv.is_python else inv.raw_executable)
		return bool(tgt) and Path(tgt.replace('\\', '/')).name.lower() in CommandInspector.__HARNESS_SCRIPTS
	# @used-by :meth:`CommandInspector.__scan_invocations()`
	@staticmethod
	def __is_rigged(inv: ParsedInvocation) -> bool:
		return inv.executable in ('false', 'throw') or (inv.executable in ('exit', 'return') and bool(inv.args) and (val := inv.args[0].lstrip('$')).isdigit() and 0 != int(val))
	# @used-by :meth:`CommandInspector.shell_test_delete_targets()`
	@staticmethod
	def __iter_delete_paths(cmd: str) -> list[str]:
		out: list[str] = []
		for inv in CommandParser.parse_all(cmd):
			exe = CommandInspector.__norm_exe(inv.raw_executable)
			if exe in CommandInspector.__DELETE_EXES:
				out.extend((a for a in inv.args if CommandInspector.__is_cmd_path(a)))
			elif 'git' == exe and inv.args and 'rm' == inv.args[0].lower():
				out.extend((a for a in inv.args[1:] if CommandInspector.__is_cmd_path(a)))
		return out
	# @used-by :meth:`CommandInspector.__classify_inv()`
	@staticmethod
	def __match_direct_script(inv: ParsedInvocation) -> bool | None:
		exe = CommandInspector.__norm_exe(inv.raw_executable)
		hit = (not (inv.is_python and 'inline_code' == inv.python_target_kind)) and ((inv.is_python and 'script' == inv.python_target_kind and CodeClassifier.is_test_file(inv.python_target)) or (exe in CommandInspector.__DIRECT_EXES and CommandInspector.__has_single_test(inv.args)) or (any((k in exe for k in ('regression', 'spec', 'test'))) and CodeClassifier.is_test_file(inv.raw_executable)))
		return False if hit else None
	# @used-by :meth:`CommandInspector.__classify_inv()`
	@staticmethod
	def __match_go_cargo(inv: ParsedInvocation) -> bool | None:
		exe, args, r = (CommandInspector.__norm_exe(inv.raw_executable), inv.args, None)
		if 'go' == exe and args and 'test' == args[0].lower():
			r = ('./...' in args) and (not CommandInspector.__has_flag(args[1:], ('-run',)))
		elif 'cargo' == exe and args and 'test' == args[0].lower():
			r = (not CommandInspector.__has_flag(args[1:], ('--test',))) and (0 == len([t for t in args[1:] if (not t.startswith('-')) and '--' != t]))
		return r
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`CommandInspector.__classify_inv()`
	# @uses :meth:`Df.Harness.Tdd.NarrowPytestFlagSpecification.NarrowPytestFlagSpecification.has_narrowing_subdir()`
	@staticmethod
	def __match_harness_run_tests(inv: ParsedInvocation) -> bool | None:
		r: bool | None = None
		if CommandInspector.__is_harness_script(inv) and inv.args and 'run-tests' == inv.args[0].lower():
			pat = CommandInspector.__extract_pattern(inv.args[1:])
			r = (not CommandInspector.__has_flag(inv.args[1:], ('--module',))) and (None is pat or '*' in pat or '?' in pat) and (not NarrowPytestFlagSpecification.has_narrowing_subdir(inv.args[1:]))
		return r
	# @used-by :meth:`CommandInspector.__classify_inv()`
	@staticmethod
	def __match_js_runner(inv: ParsedInvocation) -> bool | None:
		exe, args, r = (CommandInspector.__norm_exe(inv.raw_executable), inv.args, None)
		if 'node' == exe and '--test' in args:
			r = (not CommandInspector.__has_flag(args, ('--test-name-pattern',))) and (not CommandInspector.__has_single_test(args))
		elif exe in CommandInspector.__NPM_EXES and args and ('test' == args[0].lower() or args[0].lower().startswith('test:') or (2 <= len(args) and 'run' == args[0].lower() and ('test' == args[1].lower() or args[1].lower().startswith('test:')))):
			r = (not CommandInspector.__has_flag(args, ('-t', '--grep', '--filter'))) and (not CommandInspector.__has_single_test(args))
		elif exe in CommandInspector.__JS_RUNNERS or ('playwright' == exe and args and 'test' == args[0].lower()) or ('cypress' == exe and args and 'run' == args[0].lower()):
			r = (not CommandInspector.__has_flag(args, ('-t', '--grep', '-g'))) and (not CommandInspector.__has_single_test(args))
		return r
	# 2026-12-16 "Support php vendor/bin/phpunit in CommandInspector and FailfastGate": https://github.com/dmitry-ai/harness/issues/755
	# @used-by :meth:`CommandInspector.__classify_inv()`
	@staticmethod
	def __match_other_runner(inv: ParsedInvocation) -> bool | None:
		(exe, args), r = (PhpRunnerResolver.resolve(CommandInspector.__norm_exe(inv.raw_executable), inv.args, CommandInspector.__norm_exe, CommandInspector.__PHP_RUNNERS), None)
		if exe in CommandInspector.__PHP_RUNNERS:
			r = (not CommandInspector.__has_flag(args, ('--filter',))) and (not CommandInspector.__has_single_test(args))
		elif 'dotnet' == exe and args and 'test' == args[0].lower():
			r = not CommandInspector.__has_flag(args[1:], ('--filter',))
		elif exe in CommandInspector.__JVM_EXES and any(('test' == a.lower() for a in args)):
			r = not any((a.startswith('-Dtest=') or '--tests' == a or a.startswith('--tests=') for a in args))
		elif 'rspec' == exe or (exe in ('rails', 'rake') and args and 'test' == args[0].lower()):
			r = (not CommandInspector.__has_flag(args, ('-e',))) and (not CommandInspector.__has_single_test(args))
		elif exe in CommandInspector.__SIMPLE_RUNNERS or (exe in ('just', 'make') and args and 'test' == args[0].lower()):
			r = not CommandInspector.__has_single_test(args)
		return r
	# 2026-12-13 "Recognize PowerShell build.ps1 test runs in CommandInspector": https://github.com/dmitry-ai/harness/issues/711
	# @used-by :meth:`CommandInspector.__classify_inv()`
	@staticmethod
	def __match_ps_build_runner(inv: ParsedInvocation) -> bool | None:
		tail = CommandInspector.__ps_build_script_tail(inv.args) if CommandInspector.__norm_exe(inv.raw_executable) in ('powershell', 'pwsh') else None
		skip = False if None is tail else any(('-skiptests' == a.lower() or (a.lower().startswith('-skiptests:') and a.lower().split(':', 1)[1] not in ('$false', 'false', '0')) for a in tail))
		return True if (None is not tail) and (not skip) else None
	# 2026-12-23 "Harden pytest narrowing guards and host browser slot scheduling": https://github.com/dmitry-ai/harness/issues/862
	# @used-by :meth:`CommandInspector.__classify_inv()`
	# @uses :meth:`Df.Harness.Tdd.NarrowPytestFlagSpecification.NarrowPytestFlagSpecification.match_py_runner()`
	@staticmethod
	def __match_py_runner(inv: ParsedInvocation) -> bool | None:
		return NarrowPytestFlagSpecification.match_py_runner(inv, CommandInspector.__norm_exe(inv.raw_executable))
	# @used-by :meth:`CommandInspector.__extract_inv_write_targets()`
	# @used-by :meth:`CommandInspector.__iter_delete_paths()`
	# @used-by :meth:`CommandInspector.__match_direct_script()`
	# @used-by :meth:`CommandInspector.__match_go_cargo()`
	# @used-by :meth:`CommandInspector.__match_js_runner()`
	# @used-by :meth:`CommandInspector.__match_other_runner()`
	# @used-by :meth:`CommandInspector.__match_ps_build_runner()`
	# @used-by :meth:`CommandInspector.__match_py_runner()`
	@staticmethod
	def __norm_exe(raw_exe: str) -> str:
		base = Path(str(raw_exe or '').replace('\\', '/')).name.lower()
		for suf in CommandInspector.__STRIP_SUFFIXES:
			if base.endswith(suf):
				base = base[:-len(suf)]
				break
		return base
	# @used-by :meth:`CommandInspector.__call_write_target()`
	@staticmethod
	def __open_is_write(node: ast.Call) -> bool:
		mode = node.args[1].value if 2 <= len(node.args) and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str) else next((kw.value.value for kw in node.keywords if 'mode' == kw.arg and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)), '')
		return bool(mode) and any((ch in mode for ch in ('+', 'a', 'w', 'x')))
	# @used-by :meth:`CommandInspector.__ast_write_paths()`
	# @used-by :meth:`CommandInspector.__call_write_target()`
	@staticmethod
	def __path_lit(node: ast.AST) -> str | None:
		r: str | None = None
		if isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
			name = node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else '')
			if name in ('Path', 'PosixPath', 'PurePath', 'PurePosixPath', 'PureWindowsPath', 'WindowsPath'):
				r = node.args[0].value
		return r
	# 2026-12-13 "Recognize PowerShell build.ps1 test runs in CommandInspector": https://github.com/dmitry-ai/harness/issues/711
	# @used-by :meth:`CommandInspector.__match_ps_build_runner()`
	@staticmethod
	def __ps_build_script_tail(args: tuple[str, ...]) -> tuple[str, ...] | None:
		i, target, tail = (0, '', None)
		while i < len(args):
			low = args[i].lower()
			if low in ('-c', '-command', '-e', '-ec', '-encodedcommand'):
				break
			if low in ('-f', '-file') or (not low.startswith('-')):
				idx = i + int(low in ('-f', '-file'))
				target, tail = (args[idx], args[idx + 1:]) if idx < len(args) else ('', None)
				break
			i += 1 + int(low in ('-configurationname', '-ep', '-executionpolicy', '-if', '-inputformat', '-of', '-outputformat', '-settingsfile', '-w', '-wd', '-windowstyle', '-workingdirectory'))
		return tail if 'build.ps1' == Path(target.replace('\\', '/')).name.lower() else None
	# @used-by :meth:`CommandInspector.__extract_inv_write_targets()`
	@staticmethod
	def __ps_cmdlet_targets(args: tuple[str, ...]) -> list[str]:
		hit = next((args[i + 1] for i, t in enumerate(args) if t.lower() in CommandInspector.__PS_PATH_FLAGS and i + 1 < len(args)), None)
		val = hit if None is not hit else next((a for a in args if a and (not a.startswith('-'))), None)
		return [val] if None is not val else []
	# @used-by :meth:`CommandInspector.shell_test_delete_targets()`
	# @used-by :meth:`CommandInspector.shell_write_targets()`
	@staticmethod
	def __resolve_shell_target(raw_target: str, base: Path) -> Path:
		cand = normalize_host_path(raw_target)
		return cand.resolve() if cand.is_absolute() else (base / cand).resolve()
	# @used-by :meth:`CommandInspector.classify_test_command()`
	@staticmethod
	def __scan_invocations(cmd: str) -> tuple[bool, bool, bool, bool, list[str]]:
		has_ord, ord_full, has_land, rigged, targets = (False, False, False, False, [])
		for idx, inv in enumerate(CommandParser.parse_all(cmd)):
			rigged = rigged or (0 < idx and CommandInspector.__is_rigged(inv))
			s_ord, s_full, s_land = CommandInspector.__classify_inv(inv)
			if s_ord or s_land:
				has_ord, ord_full, has_land = (has_ord or s_ord, ord_full or s_full, has_land or s_land)
				raw = (inv.raw_executable, *((inv.python_target,) if inv.is_python and 'script' == inv.python_target_kind and inv.python_target else ()), *inv.args)
				targets.extend((t for t in raw if CommandInspector.__is_cmd_path(t)))
		return (has_ord, ord_full, has_land, rigged, targets)
	# @used-by :meth:`CommandInspector.__extract_inv_write_targets()`
	@staticmethod
	def __shell_tool_targets(exe: str, args: tuple[str, ...]) -> list[str]:
		pos = [a for a in args if a and (not a.startswith('-'))]
		if 'tee' == exe:
			r = pos
		elif 'sed' == exe:
			r = [pos[-1]] if pos and any((a.startswith('-i') or '--in-place' == a for a in args)) else []
		else:
			r = [pos[-1]] if 2 <= len(pos) else []
		return r
	# 2026-11-27 "Recognize passing worktree-land full test runs in TDD-FULL-GATE": https://github.com/dmitry-ai/harness/issues/398
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_tdd_cmd_event()`
	# @used-by :func:`agent_tools.tdd.commands.classify_test_command()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.evaluate()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__is_real_cmd_failure()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__is_std_runner()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__scope_is_ordinary_full()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.build_command_event()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__emit_fallback_receipt()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd.DfHarnessS11Wave2bTddTests.test_tdd_classifier_commands_and_lexers()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_classifier_command_inspector_and_lexers()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_build_ps1_with_colon_skip_tests_variants_is_not_classified_as_test()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_build_ps1_with_skip_tests_is_not_classified_as_test()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_build_ps1_without_skip_tests_is_full_suite()`
	# @used-by :meth:`test_tdd_build_ps1_runner.TddBuildPs1RunnerTests.test_non_executing_powershell_commands_mentioning_build_ps1_are_rejected()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_php_inline_or_non_runner_scripts_stay_unmatched()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_php_wrapper_phpunit_directory_is_full_suite()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_command_inspector_and_service_exempt_with_cpython_x_and_w_flags()`
	# @used-by :meth:`test_tdd_worktree_land_green.TddWorktreeLandGreenTests.test_command_inspector_classifies_worktree_land_variants()`
	# @used-by :meth:`test_w1a_narrow_flags_and_browser_slot.W1aNarrowFlagsAndBrowserSlotTests.test_01_narrow_pytest_flag_specification_and_command_inspector_reject_filters_and_subdirs()`
	def classify_test_command(self) -> dict:
		if not isinstance(self.__cmd, str) or not self.__cmd.strip():
			r = {'has_ordinary_test': False, 'has_worktree_land': False, 'is_full_suite': False, 'is_test_cmd': False, 'ordinary_full_suite': False, 'rigged_failure': False, 'target_paths': [], 'worktree_land_only': False}
		else:
			has_ord, ord_full, has_land, rigged, targets = CommandInspector.__scan_invocations(self.__cmd)
			if has_ord and (not ord_full) and None is not self.__scope_root and 1 >= CodeClassifier.count_repo_test_files(self.__scope_root):
				ord_full = True
			uniq = self.__unique_fn if None is not self.__unique_fn else dfa_unique_fast
			r = {'has_ordinary_test': has_ord, 'has_worktree_land': has_land, 'is_full_suite': ord_full or has_land, 'is_test_cmd': has_ord or has_land, 'ordinary_full_suite': ord_full, 'rigged_failure': rigged, 'target_paths': uniq(targets), 'worktree_land_only': has_land and (not has_ord)}
		return r
	# @used-by :func:`agent_tools.tdd.commands._extract_cmd_paths()`
	# @used-by :meth:`CommandInspector.single_test_file_in_args()`
	@staticmethod
	def extract_cmd_paths(seg: str) -> list[str]:
		return [t.value for t in ShellLexer(seg).tokenize() if 'word' == t.kind and CommandInspector.__is_cmd_path(t.value)]
	# @used-by :func:`agent_tools.tdd.commands._mask_quoted()`
	@staticmethod
	def mask_quoted(seg: str) -> str:
		text, out, cursor = (str(seg or ''), [], 0)
		for tok in ShellLexer(text).tokenize():
			if tok.quote or tok.kind in ('here_string', 'heredoc'):
				out.extend((text[cursor:tok.span.start], ' ' * (tok.span.end - tok.span.start)))
				cursor = tok.span.end
		out.append(text[cursor:])
		return ''.join(out)
	# @used-by :func:`agent_tools.tdd.commands.shell_code_write_targets()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_pre_run_command()`
	# @used-by :meth:`Df.Harness.Tdd.ServiceExempt.ServiceExempt.__is_service_command()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_classifier_command_inspector_and_lexers()`
	@staticmethod
	def shell_code_write_targets(cmd: str, *, cwd: Path | None=None) -> list[Path]:
		return CommandInspector.shell_write_targets(cmd, cwd=cwd, classifications=('production',))
	# @used-by :func:`agent_tools.tdd.commands.shell_test_delete_targets()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__eval_pre_run_command()`
	# @used-by :meth:`Df.Harness.Tdd.ServiceExempt.ServiceExempt.__is_service_command()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_classifier_command_inspector_and_lexers()`
	@staticmethod
	def shell_test_delete_targets(cmd: str, *, cwd: Path | None=None) -> list[Path]:
		r: list[Path] = []
		if isinstance(cmd, str) and cmd.strip():
			base, seen = (Path(cwd).resolve() if None is not cwd else Path.cwd().resolve(), set())
			for raw_target in CommandInspector.__iter_delete_paths(cmd):
				full = CommandInspector.__resolve_shell_target(raw_target, base)
				key = full.as_posix().lower()
				if CodeClassifier.is_test_file(full) and key not in seen:
					seen.add(key)
					r.append(full)
		return r
	# @used-by :func:`agent_tools.tdd.commands.shell_write_targets()`
	# @used-by :meth:`CommandInspector.shell_code_write_targets()`
	# @used-by :meth:`Df.Harness.Arch.ReviewerCallFilter.ReviewerCallFilter.is_unsafe_reviewer_command()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__shell_write_targets()`
	# @used-by :meth:`test_df_harness_s11_wave2b_tdd_cov1.DfHarnessS11Wave2bTddCov1Tests.test_classifier_command_inspector_and_lexers()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_command_inspector_and_service_exempt_with_cpython_x_and_w_flags()`
	@staticmethod
	def shell_write_targets(cmd: str, *, cwd: Path | None=None, classifications: tuple[str, ...] | None=None) -> list[Path]:
		r: list[Path] = []
		if isinstance(cmd, str) and cmd.strip():
			base, seen = (Path(cwd).resolve() if None is not cwd else Path.cwd().resolve(), set())
			allowed = set(classifications) if None is not classifications else None
			for raw_target in CommandInspector.__collect_write_matches(cmd):
				full = CommandInspector.__resolve_shell_target(raw_target, base)
				key = full.as_posix().lower()
				if (None is allowed or CodeClassifier(full).classify() in allowed) and key not in seen:
					seen.add(key)
					r.append(full)
		return r
	# @used-by :func:`agent_tools.tdd.commands._single_test_file_in_args()`
	@staticmethod
	def single_test_file_in_args(seg: str) -> bool:
		return CommandInspector.__has_single_test(tuple(CommandInspector.extract_cmd_paths(seg)))
	# @used-by :func:`agent_tools.tdd.commands.unwrap_watchdog_prefix()`
	@staticmethod
	def unwrap_watchdog_prefix(seg: str) -> str:
		return CommandParser.unwrap_watchdog(seg or '')[1]
