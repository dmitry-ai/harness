# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
from functools import lru_cache
from Df.Harness.Command.AnchorSpan import AnchorSpan
from Df.Harness.Command.LocalBindingResolver import LocalBindingResolver
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.PythonCliFsm import PythonCliFsm
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Command.ShellToken import ShellToken
from Df.Harness.Command.WrapperUnwrapper import WrapperUnwrapper
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
class CommandParser:
	__BLOCK_KEYWORDS = frozenset({'%', 'catch', 'do', 'else', 'elseif', 'finally', 'foreach', 'foreach-object', 'if', 'switch', 'try', 'while'})
	__DF_ISSUE_ACTIONS = frozenset({'batch-close', 'batch-create', 'close', 'comment', 'create', 'edit', 'fetch'})
	__HARNESS_TOOLS = {'df_github_issue.py': 'df_github_issue', 'harness.py': 'harness', 'upwork_project.py': 'upwork_project', 'validate_links.py': 'validate_links'}
	__LOOP_KEYWORDS = frozenset({'%', 'foreach', 'foreach-object'})
	__RECOVERY_CMDS = frozenset({'answer-check', 'answer-prepare', 'arch-check', 'arch-record-review', 'git-read', 'land-status', 'lite-disable', 'lite-enable', 'lite-status', 'recover-checkpoint', 'worktree-status'})
	__SANCTIONED_SCRIPTS = frozenset({'df_article.py', 'df_github_issue.py', 'df_proposal.py', 'df_text.py', 'harness.py', 'safe_commit.py', 'upwork_project.py', 'validate_links.py'})
	# @used-by :meth:`CommandParser.__build_invocation()`
	# @used-by :meth:`CommandParser.__tool_and_subcommand()`
	# @used-by :meth:`CommandParser.is_sanctioned_runner()`
	@staticmethod
	def __basename(tok: str) -> str:
		norm = str(tok or '').replace('\\', '/').rstrip('/').lower()
		return norm.rsplit('/', 1)[-1]
	# @used-by :meth:`CommandParser.__parse_segment()`
	@staticmethod
	def __build_invocation(raw_seg: str, span: AnchorSpan, tokens: list[ShellToken], *, wrappers, env_map: dict[str, str], redirects: list[tuple[str, str]], has_heredoc: bool, is_loop: bool) -> ParsedInvocation:
		argv = tuple((t.value for t in tokens))
		raw_exe = argv[0] if argv else ''
		base = CommandParser.__basename(raw_exe)
		exe = base[:-4] if base.endswith('.exe') else base
		is_py = bool(raw_exe) and PythonCliFsm.is_python_executable(raw_exe)
		py = PythonCliFsm.parse(list(argv)) if is_py else {'flags': (), 'is_non_exec': False, 'target': '', 'target_args': argv[1:], 'target_kind': '', 'w_options': (), 'x_options': ()}
		return ParsedInvocation(raw_segment=raw_seg, span=span, tokens=tuple(tokens), argv=argv, executable=exe, raw_executable=raw_exe, wrappers=wrappers, env_overrides=tuple(sorted(env_map.items())), is_python=is_py, is_non_exec=bool(py['is_non_exec']), python_target_kind=str(py['target_kind']), python_target=str(py['target']), python_flags=tuple(py['flags']), x_options=tuple(py['x_options']), w_options=tuple(py['w_options']), args=tuple(py['target_args']), redirects=tuple(redirects), has_heredoc=has_heredoc, is_inside_loop=is_loop)
	# @used-by :meth:`CommandParser.mask_inline_code()`
	@staticmethod
	def __collect_inline_code_spans(tokens: list[ShellToken]) -> list[AnchorSpan]:
		spans: list[AnchorSpan] = []
		for idx, tok in enumerate(tokens):
			if tok.kind in ('here_string', 'heredoc'):
				spans.append(tok.span)
			elif 'word' == tok.kind and tok.value in ('-c', '-e') and idx + 1 < len(tokens) and 'word' == tokens[idx + 1].kind:
				spans.append(tokens[idx + 1].span)
		return spans
	# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :meth:`CommandParser.__parse_tokens()`
	@staticmethod
	def __extract_block_bodies(seg: list[ShellToken]) -> tuple[list[str], bool]:
		bodies: list[str] = []
		low_words = {t.value.lower() for t in seg if 'word' == t.kind}
		is_loop = bool(low_words & CommandParser.__LOOP_KEYWORDS)
		if is_loop or bool(low_words & CommandParser.__BLOCK_KEYWORDS):
			for tok in seg:
				if 'scriptblock' == tok.kind and tok.value.strip():
					bodies.append(tok.value)
		return (bodies, is_loop)
	# @used-by :meth:`CommandParser.__parse_segment()`
	@staticmethod
	def __partition_redirects(tokens: list[ShellToken]) -> tuple[list[ShellToken], list[tuple[str, str]], bool]:
		words, redirs, has_hd, i, n = ([], [], False, 0, len(tokens))
		while i < n:
			tok = tokens[i]
			if 'heredoc' == tok.kind:
				has_hd = True
				i += 1
			elif 'redirect' == tok.kind:
				has_hd = has_hd or tok.value in ('<<', '<<-')
				tgt = tokens[i + 1].value if i + 1 < n and 'word' == tokens[i + 1].kind else ''
				redirs.append((tok.value, tgt))
				i += 2 if tgt else 1
			else:
				words.append(tok)
				i += 1
		return (words, redirs, has_hd)
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	# @used-by :meth:`CommandParser.parse_all()`
	@classmethod
	@lru_cache(maxsize=512)
	def __parse_cached(cls, command: str) -> tuple[ParsedInvocation, ...]:
		return tuple(cls.__parse_tokens(command, LocalBindingResolver(), is_loop=False))
	# @used-by :meth:`CommandParser.__parse_tokens()`
	@staticmethod
	def __parse_segment(raw_cmd: str, seg: list[ShellToken], resolver: LocalBindingResolver, *, is_loop: bool) -> ParsedInvocation | None:
		r: ParsedInvocation | None = None
		words, redirs, has_hd = CommandParser.__partition_redirects(seg)
		if words and (not resolver.consume_assignment(words)):
			resolved = resolver.resolve_tokens(words)
			wrappers, tail, env_over = WrapperUnwrapper.unwrap(resolved)
			if tail:
				span = AnchorSpan(seg[0].span.start, seg[-1].span.end)
				r = CommandParser.__build_invocation(raw_cmd[span.start:span.end].strip(), span, tail, wrappers=wrappers, env_map={**resolver.env_vars, **env_over}, redirects=redirs, has_heredoc=has_hd, is_loop=is_loop)
		return r
	# @used-by :meth:`CommandParser.__parse_cached()`
	@classmethod
	def __parse_tokens(cls, raw_cmd: str, resolver: LocalBindingResolver, *, is_loop: bool) -> list[ParsedInvocation]:
		out: list[ParsedInvocation] = []
		for seg in ShellLexer(raw_cmd).split_token_segments():
			bodies, seg_loop = cls.__extract_block_bodies(seg)
			if bodies:
				for body in bodies:
					out.extend(cls.__parse_tokens(body, resolver, is_loop=is_loop or seg_loop))
			else:
				inv = cls.__parse_segment(raw_cmd, seg, resolver, is_loop=is_loop)
				if None is not inv:
					out.append(inv)
		return out
	# @used-by :meth:`CommandParser.classify_harness_tool()`
	# @used-by :meth:`CommandParser.classify_invocation()`
	# @used-by :meth:`CommandParser.is_clean_harness_recovery()`
	# @used-by :meth:`CommandParser.is_df_issue_command()`
	@staticmethod
	def __tool_and_subcommand(inv: ParsedInvocation) -> tuple[str, str] | None:
		r: tuple[str, str] | None = None
		if not inv.is_non_exec:
			if inv.is_python and 'script' == inv.python_target_kind:
				stem = CommandParser.__HARNESS_TOOLS.get(CommandParser.__basename(inv.python_target))
				if None is not stem:
					r = (stem, inv.args[0].lower() if inv.args else '')
			elif not inv.is_python:
				stem = CommandParser.__HARNESS_TOOLS.get(CommandParser.__basename(inv.raw_executable))
				if None is not stem:
					r = (stem, inv.args[0].lower() if inv.args else '')
		return r
	# @used-by :func:`Df.Harness.lib.hook_verif_ops.dfh_is_shadow_replay_cmd()`
	# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__is_plan_commit()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.missing_failfast_flag()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.missing_timeout_guard()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.match_excluded_cli()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.__inv_category()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__scan_segment_calls()`
	# @used-by :meth:`Df.Harness.Tdd.ServiceExempt.ServiceExempt.__is_service_inv()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_cpython_script_and_double_dash_parsing()`
	@classmethod
	def classify_harness_tool(cls, command: str) -> tuple[str, str] | None:
		r: tuple[str, str] | None = None
		for inv in cls.parse_all(command):
			hit = cls.__tool_and_subcommand(inv)
			if None is not hit:
				r = hit
				break
		return r
	# 2026-12-14 "Track positive primary inspection steps across platform turn scanners": https://github.com/dmitry-ai/harness/issues/718
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_tdd_cmd_event()`
	# @used-by :func:`Df.Harness.lib.trace_inspection.dfh_classify_shell_tracking()`
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__check_inv()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.__infra_subcommand()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__is_ok_cleanup_cmd()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__inv_wrapper_target()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__is_non_test_tool()`
	@classmethod
	def classify_invocation(cls, inv: ParsedInvocation) -> tuple[str, str] | None:
		return cls.__tool_and_subcommand(inv)
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__shell_violates_raw()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__may_touch_turns()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.expand_ps_var_paths()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_local_binding_resolver_respects_single_quote_verbatim()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_segments_wrappers_and_python_edge_modes()`
	@staticmethod
	def expand_local_vars(command: str) -> str:
		return LocalBindingResolver().expand_text(command)
	# @used-by :meth:`Df.Harness.Git.GitReadAudit.GitReadAudit.__has_opt_locks_env()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCommandGuard.WorktreeCommandGuard.__has_managed_delete()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_local_binding_resolver_respects_single_quote_verbatim()`
	@staticmethod
	def extract_local_bindings(command: str) -> dict[str, dict[str, str]]:
		resolver = LocalBindingResolver()
		for seg in ShellLexer(command).split_token_segments():
			resolver.consume_assignment(seg)
		return {'env': dict(resolver.env_vars), 'local': dict(resolver.local_vars)}
	# @used-by :meth:`Df.Harness.Gate.RecoveryExemptionPolicy.RecoveryExemptionPolicy.is_recovery_command()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_facade_helpers_cover_watchdog_masking_and_recovery()`
	@classmethod
	def is_clean_harness_recovery(cls, command: str) -> bool:
		invs = cls.parse_all(command)
		r = False
		if 1 == len(invs):
			inv = invs[0]
			hit = cls.__tool_and_subcommand(inv)
			r = None is not hit and 'harness' == hit[0] and hit[1] in cls.__RECOVERY_CMDS and (not inv.redirects) and (not inv.has_heredoc)
		return r
	# @used-by :func:`Df.Harness.lib.issue.dfh_is_df_issue_command_text()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_cpython_script_and_double_dash_parsing()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_facade_helpers_cover_watchdog_masking_and_recovery()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_local_binding_resolver_respects_single_quote_verbatim()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_powershell_foreach_and_herestring_heredoc_isolation()`
	@classmethod
	def is_df_issue_command(cls, command: str) -> bool:
		r = False
		for inv in cls.parse_all(command):
			hit = cls.__tool_and_subcommand(inv)
			if None is not hit and 'df_github_issue' == hit[0] and hit[1] in cls.__DF_ISSUE_ACTIONS:
				r = True
				break
		return r
	# @used-by :meth:`Df.Harness.Git.BrowserShortcutAudit.BrowserShortcutAudit.__unsanctioned_text()`
	# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.__is_sanctioned()`
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.unpersisted_http_fetch_commands()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_cpython_script_and_double_dash_parsing()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_segments_wrappers_and_python_edge_modes()`
	@classmethod
	def is_sanctioned_runner(cls, command: str) -> bool:
		r = False
		for inv in cls.parse_all(command):
			if inv.is_non_exec or (inv.is_python and 'inline_code' == inv.python_target_kind):
				continue
			script = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
			is_test_mod = inv.is_python and 'module' == inv.python_target_kind and inv.python_target in ('pytest', 'unittest')
			if is_test_mod or cls.__basename(script) in cls.__SANCTIONED_SCRIPTS or inv.executable in ('pytest', 'unittest'):
				r = True
				break
		return r
	# @used-by :meth:`test_command_ir.TestCommandIr.test_facade_helpers_cover_watchdog_masking_and_recovery()`
	@classmethod
	def mask_inline_code(cls, command: str) -> str:
		text = str(command or '')
		spans = cls.__collect_inline_code_spans(ShellLexer(text).tokenize())
		if not spans:
			r = text
		else:
			out, cursor = ([], 0)
			for sp in spans:
				if sp.start >= cursor:
					out.append(text[cursor:sp.start])
					out.append('""')
					cursor = sp.end
			out.append(text[cursor:])
			r = ''.join(out)
		return r
	# @used-by :func:`Df.Harness.lib.hook_opencode_pretool_ops._build_oc_tdd_cmd_event()`
	# @used-by :func:`Df.Harness.lib.trace_inspection.dfh_classify_shell_tracking()`
	# @used-by :meth:`CommandParser.classify_harness_tool()`
	# @used-by :meth:`CommandParser.is_clean_harness_recovery()`
	# @used-by :meth:`CommandParser.is_df_issue_command()`
	# @used-by :meth:`CommandParser.is_sanctioned_runner()`
	# @used-by :meth:`CommandParser.parse_first()`
	# @used-by :meth:`CommandParser.unwrap_watchdog()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__extract_command_paths()`
	# @used-by :meth:`Df.Harness.Arch.ReviewerCallFilter.ReviewerCallFilter.is_unsafe_reviewer_command()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__shell_violates_raw()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.CommandAstProvider.CommandAstProvider.parse()`
	# @used-by :meth:`Df.Harness.Gate.BatchSynthesisGate.BatchSynthesisGate.__runs_build_analyses()`
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.check()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__worktree_full_suite_deny()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__runs_record_step()`
	# @used-by :meth:`Df.Harness.Gate.LegacyPowerShellGate.LegacyPowerShellGate.__scan_command()`
	# @used-by :meth:`Df.Harness.Gate.ServerHygieneGate.ServerHygieneGate.__is_remote_cmd()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_command()`
	# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.__is_inline_exec()`
	# @used-by :meth:`Df.Harness.Git.GitReadAudit.GitReadAudit.__has_opt_locks_env()`
	# @used-by :meth:`Df.Harness.Git.GitSegmentExtractor.GitSegmentExtractor.extract()`
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.__has_adhoc_http_client()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCommandGuard.WorktreeCommandGuard.__has_managed_delete()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCommandGuard.WorktreeCommandGuard.__has_raw_wt_remove()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__is_harness_cli()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_harness_cli_cmd()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.match_excluded_cli()`
	# @used-by :meth:`Df.Harness.Issue.RepoInitExtractor.RepoInitExtractor.extract()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.__infra_subcommand()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.classify_command()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__is_ok_cleanup_cmd()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__parse_invs()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__collect_write_matches()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__iter_delete_paths()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__scan_invocations()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__safe_commit_repo()`
	# @used-by :meth:`Df.Harness.Tdd.ServiceExempt.ServiceExempt.__is_service_command()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_local_binding_resolver_respects_single_quote_verbatim()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_powershell_foreach_and_herestring_heredoc_isolation()`
	# @used-by :meth:`test_primary_inspection_counter.PrimaryInspectionCounterTests.test_02_real_reads_subagents_collectors_and_chained_git_read_count_as_primary_inspection()`
	@classmethod
	def parse_all(cls, command: str) -> list[ParsedInvocation]:
		# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
		return list(cls.__parse_cached(str(command or '')))
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.missing_failfast_flag()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.missing_timeout_guard()`
	# @used-by :meth:`Df.Harness.Gate.RecoveryExemptionPolicy.RecoveryExemptionPolicy.is_recovery_command()`
	# @used-by :meth:`Df.Harness.Gate.TurnBeginCommandSpecification.TurnBeginCommandSpecification.__evaluate_answer_cmd()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_cpython_cli_fsm_matches_live_interpreter()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_cpython_script_and_double_dash_parsing()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_facade_helpers_cover_watchdog_masking_and_recovery()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_segments_wrappers_and_python_edge_modes()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_shell_lexer_value_objects_and_wrappers()`
	@classmethod
	def parse_first(cls, command: str) -> ParsedInvocation | None:
		invs = cls.parse_all(command)
		return invs[0] if invs else None
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.unwrap_watchdog_prefix()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_facade_helpers_cover_watchdog_masking_and_recovery()`
	# @used-by :meth:`test_command_ir.TestCommandIr.test_segments_wrappers_and_python_edge_modes()`
	@classmethod
	def unwrap_watchdog(cls, command: str) -> tuple[bool, str]:
		text = str(command or '')
		invs = cls.parse_all(text)
		r = (False, text)
		if invs and any(('watchdog' == w.kind for w in invs[0].wrappers)):
			toks = invs[0].tokens
			if toks:
				r = (True, text[toks[0].span.start:toks[-1].span.end].strip())
		return r
