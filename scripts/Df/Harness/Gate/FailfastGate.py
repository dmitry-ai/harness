# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.AnchorSpan import AnchorSpan
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.PhpRunnerResolver import PhpRunnerResolver
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
import os
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class FailfastGate:
	__DEFAULT_WATCHDOG_TIMEOUT = 300
	__HARNESS_SCRIPT = (Path(__file__).resolve().parents[3] / 'harness.py').as_posix()
	__JS_RUNNERS = frozenset({'ava', 'jest', 'mocha', 'tap', 'vitest'})
	__MIN_SYNC_WAIT_MS = 5000
	__PHP_RUNNERS = frozenset({'pest', 'phpunit'})
	__STRIP_SUFFIXES = ('.bat', '.cmd', '.exe', '.phar')
	__TARGET_SYNC_WAIT_MS = 10000
	__UNSAFE_CHARS = frozenset({'$', '&', '(', ';', '<', '>', '`', '|'})
	# @used-by :meth:`FailfastGate.__match_other_runner()`
	# @used-by :meth:`FailfastGate.__match_py_or_js_runner()`
	@staticmethod
	def __anchor_token_span(inv: ParsedInvocation, target: str, *, include_next: str | None=None) -> AnchorSpan:
		r = inv.tokens[0].span if inv.tokens else inv.span
		low_t = target.lower()
		for idx, tok in enumerate(inv.tokens):
			val = Path(tok.value.replace('\\', '/')).name.lower()
			if val == low_t or FailfastGate.__norm_exe(val) == low_t:
				nxt = inv.tokens[idx + 1] if None is not include_next and idx + 1 < len(inv.tokens) and inv.tokens[idx + 1].value.lower() == include_next else None
				r = AnchorSpan(tok.span.start, nxt.span.end if None is not nxt else tok.span.end)
				break
		return r
	# @used-by :meth:`FailfastGate.__normalize_test_cmd()`
	@staticmethod
	def __apply_sync_wait(args: dict, overwrite: dict) -> None:
		if True is not args.get('IsDaemon'):
			wait_ms = FailfastGate.__parse_wait_ms(args.get('WaitMsBeforeAsync'))
			if None is wait_ms or FailfastGate.__MIN_SYNC_WAIT_MS > wait_ms:
				overwrite['WaitMsBeforeAsync'] = FailfastGate.__TARGET_SYNC_WAIT_MS
	# @used-by :meth:`FailfastGate.__normalize_test_cmd()`
	@staticmethod
	def __apply_timeout_guard(cur: str, segs: list[str], is_single: bool) -> tuple[str | None, str]:
		deny, out_cmd = (None, cur)
		miss_t = [mt for seg in segs if None is not (mt := FailfastGate.missing_timeout_guard(seg))]
		if miss_t:
			label, hint = miss_t[0]
			if is_single and FailfastGate.__is_safe_watchdog_wrap(cur):
				out_cmd = FailfastGate.__wrap_watchdog_cmd(cur)
			else:
				deny = f'Unbounded test command ({label}) omits a watchdog timeout and stdin detachment; use {hint}.'
		return (deny, out_cmd)
	# @used-by :meth:`FailfastGate.__runner_anchor_and_check()`
	@staticmethod
	def __has_failfast(label: str, args: tuple[str, ...]) -> bool:
		if 'unittest' == label:
			r = any(('--failfast' == a or (a.startswith('-') and (not a.startswith('--')) and 'f' in a[1:]) for a in args))
		elif 'pytest' == label:
			r = any((a in ('-x', '--exitfirst', '--maxfail') or a.startswith('--maxfail=') for a in args))
		elif 'js-test' == label:
			r = any((a in ('--bail', '-b', '--max-failures') or a.startswith(('--bail=', '--max-failures=')) for a in args))
		elif 'go-test' == label:
			r = '-failfast' in args
		elif 'phpunit' == label:
			r = any((a in ('--stop-on-failure', '--bail') for a in args))
		else:
			r = any((a in ('--fail-fast', '--only-failures') for a in args))
		return r
	# @used-by :meth:`FailfastGate.missing_timeout_guard()`
	@staticmethod
	def __has_pytest_timeout(args: tuple[str, ...]) -> bool:
		r = False
		for idx, tok in enumerate(args):
			if tok.startswith('--timeout=') and tok[10:11].isdigit():
				r = True
				break
			if '--timeout' == tok and idx + 1 < len(args) and args[idx + 1][:1].isdigit():
				r = True
				break
		return r
	# @used-by :meth:`FailfastGate.__normalize_test_cmd()`
	@staticmethod
	def __inject_missing_failfast(cmd: str, segs: list[str], is_single: bool) -> tuple[str | None, str]:
		deny, cur = (None, cmd)
		missing = [(seg, miss) for seg in segs if None is not (miss := FailfastGate.missing_failfast_flag(seg))]
		if missing:
			_, (label, flag, _) = missing[0]
			if not is_single:
				deny = f'Multi-segment test command ({label}) omits fail-fast flag "{flag}"; add "{flag}" or use harness.py run-tests.'
			else:
				m_cmd = FailfastGate.missing_failfast_flag(cur)
				if None is not m_cmd:
					pos = m_cmd[2].end
					cur = f'{cur[:pos]} {flag}{cur[pos:]}'
		return (deny, cur)
	# @used-by :meth:`FailfastGate.__apply_timeout_guard()`
	@staticmethod
	def __is_safe_watchdog_wrap(cmd: str) -> bool:
		text = str(cmd or '')
		r = '\r' not in text and '\n' not in text
		if r:
			for tok in ShellLexer(text).tokenize():
				if tok.kind in ('here_string', 'heredoc', 'op', 'redirect', 'scriptblock', 'subshell'):
					r = False
					break
				if (not tok.quote) and any((ch in FailfastGate.__UNSAFE_CHARS for ch in tok.raw)):
					r = False
					break
		return r
	# 2026-12-16 "Support php vendor/bin/phpunit in CommandInspector and FailfastGate": https://github.com/dmitry-ai/harness/issues/755
	# @used-by :meth:`FailfastGate.__runner_anchor_and_check()`
	@staticmethod
	def __match_other_runner(inv: ParsedInvocation, exe: str) -> tuple[str, str, AnchorSpan] | None:
		(exe, args), r = (PhpRunnerResolver.resolve(exe, inv.args, FailfastGate.__norm_exe, FailfastGate.__PHP_RUNNERS), None)
		if 'go' == exe and args and 'test' == args[0].lower():
			r = ('go-test', '-failfast', FailfastGate.__anchor_token_span(inv, 'go', include_next='test'))
		elif exe in FailfastGate.__PHP_RUNNERS:
			r = ('phpunit', '--stop-on-failure', FailfastGate.__anchor_token_span(inv, exe))
		elif 'rspec' == exe:
			r = ('rspec', '--fail-fast', FailfastGate.__anchor_token_span(inv, 'rspec'))
		return r
	# @used-by :meth:`FailfastGate.__runner_anchor_and_check()`
	@staticmethod
	def __match_py_or_js_runner(inv: ParsedInvocation, exe: str) -> tuple[str, str, AnchorSpan] | None:
		args, r = (inv.args, None)
		mod = inv.python_target.lower() if inv.is_python and 'module' == inv.python_target_kind else ''
		if 'unittest' == mod:
			r = ('unittest', '-f', FailfastGate.__anchor_token_span(inv, 'unittest', include_next='discover'))
		elif 'pytest' == mod or 'pytest' == exe:
			r = ('pytest', '-x', FailfastGate.__anchor_token_span(inv, 'pytest'))
		elif exe in FailfastGate.__JS_RUNNERS:
			r = ('js-test', '--bail', FailfastGate.__anchor_token_span(inv, exe, include_next='run' if 'vitest' == exe else None))
		elif ('playwright' == exe and args and 'test' == args[0].lower()) or ('cypress' == exe and args and 'run' == args[0].lower()):
			r = ('js-test', '--bail', FailfastGate.__anchor_token_span(inv, exe, include_next=args[0].lower()))
		return r
	# @used-by :meth:`FailfastGate.__anchor_token_span()`
	# @used-by :meth:`FailfastGate.__match_other_runner()`
	# @used-by :meth:`FailfastGate.__runner_anchor_and_check()`
	# @used-by :meth:`FailfastGate.missing_timeout_guard()`
	@staticmethod
	def __norm_exe(raw_exe: str) -> str:
		base = Path(str(raw_exe or '').replace('\\', '/')).name.lower()
		for suf in FailfastGate.__STRIP_SUFFIXES:
			if base.endswith(suf):
				base = base[:-len(suf)]
				break
		return base
	# @used-by :meth:`FailfastGate.evaluate()`
	@staticmethod
	def __normalize_test_cmd(cmd: str, args: dict) -> tuple[str | None, dict | None]:
		lexer = ShellLexer(cmd)
		segs = lexer.split_segments()
		has_pipe_nl = any(('op' == t.kind and t.value in ('|', '|&', '\n') for t in lexer.tokenize()))
		is_single = (1 == len(segs)) and (not has_pipe_nl)
		deny, cur = FailfastGate.__inject_missing_failfast(cmd, segs, is_single)
		overwrite: dict = {}
		if None is deny:
			deny, cur = FailfastGate.__apply_timeout_guard(cur, [cur.strip()] if is_single else segs, is_single)
		if None is deny:
			if cur != cmd:
				overwrite['CommandLine'] = cur
			FailfastGate.__apply_sync_wait(args, overwrite)
		return (deny, overwrite if overwrite else None)
	# @used-by :meth:`FailfastGate.__apply_sync_wait()`
	@staticmethod
	def __parse_wait_ms(raw) -> int | None:
		r = None
		if isinstance(raw, int) and (not isinstance(raw, bool)):
			r = raw
		elif isinstance(raw, str) and raw.strip().lstrip('-').isdigit():
			r = int(raw.strip())
		return r
	# @used-by :meth:`FailfastGate.missing_failfast_flag()`
	@staticmethod
	def __runner_anchor_and_check(inv: ParsedInvocation) -> tuple[str, str, AnchorSpan] | None:
		exe = FailfastGate.__norm_exe(inv.raw_executable)
		hit = FailfastGate.__match_py_or_js_runner(inv, exe) or FailfastGate.__match_other_runner(inv, exe)
		return None if None is hit or FailfastGate.__has_failfast(hit[0], inv.args) else hit
	# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
	# @used-by :meth:`FailfastGate.__worktree_full_suite_deny()`
	@staticmethod
	def __inv_arg_targets(invs: list[ParsedInvocation], base_cwd: Path | None) -> list[str]:
		skip = frozenset({'discover', 'run', 'run-tests', 'test'})
		out: list[str] = []
		for inv in invs:
			for tok in inv.args:
				if tok and (not tok.startswith('-')) and tok.lower() not in skip and ('/' in tok or '\\' in tok or (None is not base_cwd and (base_cwd / tok).exists())):
					out.append(tok)
		return out
	# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
	# @used-by :meth:`FailfastGate.evaluate()`
	@staticmethod
	def __worktree_full_suite_deny(cmd: str, info: dict, cwd: str | Path | None) -> str | None:
		r: str | None = None
		if info.get('ordinary_full_suite') and '1' != os.environ.get('HARNESS_LAND_VERIFIER'):
			invs = [inv for inv in CommandParser.parse_all(cmd) if not inv.is_non_exec]
			opt_out = any(('--force-full-suite' in inv.args or any(('HARNESS_LAND_VERIFIER' == k and '1' == v for k, v in inv.env_overrides)) for inv in invs))
			if not opt_out:
				base_cwd = Path(cwd).resolve() if None is not cwd and str(cwd).strip() else None
				targets = FailfastGate.__inv_arg_targets(invs, base_cwd)
				in_wt = any((FailfastGate.is_linked_worktree_path(t, base_cwd) for t in targets)) if targets else FailfastGate.is_linked_worktree_path(base_cwd)
				if in_wt:
					r = 'Manual full test suite run is blocked inside a linked worktree; run targeted module tests (--module / -k / single test file) and let worktree-land execute the full suite (or pass --force-full-suite).'
		return r
	# @used-by :meth:`FailfastGate.__apply_timeout_guard()`
	@staticmethod
	def __wrap_watchdog_cmd(cmd: str) -> str:
		return f'python "{FailfastGate.__HARNESS_SCRIPT}" test-watchdog --timeout {FailfastGate.__DEFAULT_WATCHDOG_TIMEOUT} {cmd.strip()}'
	# @used-by :func:`agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_analyzers_and_checkers()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_failfast_gate_detects_missing_stop_on_failure_on_php_phpunit()`
	# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03b_failfast_and_rules_server_gate_worktree_guard()`
	def evaluate(self, name: str, args: dict, *, cwd: str | Path | None=None) -> tuple[str | None, dict | None]:
		r: tuple[str | None, dict | None] = (None, None)
		if 'run_command' == name:
			cmd = str(args.get('CommandLine') or '')
			# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
			info = CommandInspector(cmd).classify_test_command()
			if info.get('is_test_cmd'):
				wt_deny = FailfastGate.__worktree_full_suite_deny(cmd, info, cwd)
				r = (wt_deny, None) if None is not wt_deny else FailfastGate.__normalize_test_cmd(cmd, args)
		return r
	# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_run_tests()`
	# @used-by :meth:`FailfastGate.__worktree_full_suite_deny()`
	@staticmethod
	def is_linked_worktree_path(raw: str | Path | None, base_cwd: Path | None=None) -> bool:
		r = False
		if None is not raw and str(raw).strip():
			cand = Path(str(raw).strip())
			resolved = cand.resolve() if cand.is_absolute() else ((base_cwd / cand).resolve() if None is not base_cwd else None)
			if None is not resolved:
				for anc in (resolved, *resolved.parents):
					git_entry = anc / '.git'
					if git_entry.exists():
						r = git_entry.is_file()
						break
		return r
	# @used-by :func:`agent_tools.failfast_gate.missing_failfast_flag()`
	# @used-by :meth:`Df.Harness.Tdd.Evaluator.Evaluator.__collect_failfast_warnings()`
	# @used-by :meth:`FailfastGate.__inject_missing_failfast()`
	# @used-by :meth:`test_tdd_php_runner.TddPhpRunnerTests.test_failfast_gate_detects_missing_stop_on_failure_on_php_phpunit()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	@staticmethod
	def missing_failfast_flag(seg: str) -> tuple[str, str, AnchorSpan] | None:
		r: tuple[str, str, AnchorSpan] | None = None
		if isinstance(seg, str) and seg.strip():
			hit_tool = CommandParser.classify_harness_tool(seg)
			if not (None is not hit_tool and hit_tool[0] in ('harness', 'upwork_project') and 'run-tests' == hit_tool[1]):
				inv = CommandParser.parse_first(seg)
				if None is not inv and (not inv.is_non_exec):
					r = FailfastGate.__runner_anchor_and_check(inv)
		return r
	# @used-by :func:`agent_tools.failfast_gate.missing_timeout_guard()`
	# @used-by :meth:`FailfastGate.__apply_timeout_guard()`
	# @used-by :meth:`test_tdd_receipts_and_command_consumers.TestTddReceiptsAndCommandConsumers.test_cdp_bypass_trace_review_and_gate_consumers_quine_safe()`
	@staticmethod
	def missing_timeout_guard(seg: str) -> tuple[str, str] | None:
		r: tuple[str, str] | None = None
		if isinstance(seg, str) and seg.strip():
			inv = CommandParser.parse_first(seg.strip())
			hit_tool = CommandParser.classify_harness_tool(seg)
			is_run_tests = None is not hit_tool and hit_tool[0] in ('harness', 'upwork_project') and 'run-tests' == hit_tool[1]
			has_wd = None is not inv and any(('watchdog' == w.kind for w in inv.wrappers))
			if None is not inv and (not inv.is_non_exec) and (not is_run_tests) and (not has_wd):
				exe = FailfastGate.__norm_exe(inv.raw_executable)
				if inv.is_python and 'module' == inv.python_target_kind and 'unittest' == inv.python_target.lower():
					r = ('unittest', 'harness.py run-tests --module-timeout 300 or harness.py test-watchdog --timeout 300')
				elif ((inv.is_python and 'module' == inv.python_target_kind and 'pytest' == inv.python_target.lower()) or 'pytest' == exe) and (not FailfastGate.__has_pytest_timeout(inv.args)):
					r = ('pytest', '--timeout=<S> or harness.py test-watchdog --timeout 300')
		return r
