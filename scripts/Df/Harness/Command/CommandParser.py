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
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	__LOOP_KEYWORDS = frozenset({'%', 'do', 'foreach', 'foreach-object', 'while'})
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	__MAX_LOOP_DEPTH = 2
	__MAX_LOOP_EXPANSIONS = 64
	__RECOVERY_CMDS = frozenset({'answer-check', 'answer-prepare', 'arch-check', 'arch-record-review', 'git-read', 'land-status', 'lite-disable', 'lite-enable', 'lite-status', 'recover-checkpoint', 'worktree-status'})
	__SANCTIONED_SCRIPTS = frozenset({'df_article.py', 'df_github_issue.py', 'df_proposal.py', 'df_text.py', 'harness.py', 'safe_commit.py', 'upwork_project.py', 'validate_links.py'})
	# @used-by :meth:`CommandParser.__build_invocation()`
	# @used-by :meth:`CommandParser.__tool_and_subcommand()`
	# @used-by :meth:`CommandParser.is_sanctioned_runner()`
	@staticmethod
	def __basename(tok: str) -> str:
		norm = str(tok or '').replace('\\', '/').rstrip('/').lower()
		return norm.rsplit('/', 1)[-1]
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__parse_assignment_rhs()`
	# @used-by :meth:`CommandParser.__parse_posix_tail()`
	# @used-by :meth:`CommandParser.__parse_segment()`
	@staticmethod
	def __build_from_words(raw_cmd: str, seg_parts: tuple[list[ShellToken], list[ShellToken], list[tuple[str, ShellToken | None]]], resolver: LocalBindingResolver, flags: tuple[bool, bool]) -> ParsedInvocation | None:
		seg, words, raw_redirs = seg_parts
		resolved = resolver.resolve_tokens(words)
		redirs = resolver.resolve_redirects(raw_redirs)
		wrappers, tail, env_over = WrapperUnwrapper.unwrap(resolved)
		span = AnchorSpan(seg[0].span.start, seg[-1].span.end)
		return CommandParser.__build_invocation(raw_cmd[span.start:span.end].strip(), span, tail, wrappers=wrappers, env_map={**resolver.env_vars, **env_over}, redirects=redirs, has_heredoc=flags[0], is_loop=flags[1]) if tail else None
	# @used-by :meth:`CommandParser.__build_from_words()`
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
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__parse_tokens()`
	@classmethod
	def __expand_block_bodies(cls, seg: list[ShellToken], bodies: list[str], resolver: LocalBindingResolver, ctx: tuple[bool, int, list[int]]) -> list[ParsedInvocation]:
		is_loop, depth, budget = ctx
		fe_var = LocalBindingResolver.extract_foreach_var_name(seg) if is_loop else None
		fe = resolver.extract_foreach_spec(seg) if None is not fe_var else None
		if None is not fe and depth < cls.__MAX_LOOP_DEPTH and len(fe[1]) <= budget[0]:
			budget[0] -= len(fe[1])
			out, clones = cls.__parse_unrolled_foreach(bodies, fe, resolver, (depth + 1, budget))
		else:
			out, clones = cls.__parse_cloned_bodies(bodies, resolver, fe_var, (is_loop, depth + 1, budget))
		resolver.evict_changed_from(clones)
		if None is not fe_var:
			resolver.evict_local_var(fe_var)
		return out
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
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__parse_assignment_rhs()`
	@classmethod
	def __extract_rhs_tokens(cls, raw_cmd: str, seg: list[ShellToken], words: list[ShellToken]) -> tuple[list[ShellToken], bool, str]:
		if 2 <= len(words) and 'word' == words[1].kind and '=' == words[1].value:
			r: tuple[list[ShellToken], bool, str] = (words[2:], False, raw_cmd)
		elif words and '=' in words[0].raw:
			raw_rhs = raw_cmd[seg[0].span.start:seg[-1].span.end].split('=', 1)[1].strip()
			r = (cls.__partition_redirects(ShellLexer(raw_rhs).tokenize())[0] if raw_rhs else [], not words[0].value.startswith('$'), raw_rhs)
		else:
			r = ([], False, raw_cmd)
		return r
	# @used-by :meth:`CommandParser.__extract_rhs_tokens()`
	# @used-by :meth:`CommandParser.__parse_segment()`
	# @used-by :meth:`CommandParser.redirect_targets_with_meta()`
	@staticmethod
	def __partition_redirects(tokens: list[ShellToken]) -> tuple[list[ShellToken], list[tuple[str, ShellToken | None]], bool]:
		words, redirs, has_hd, i, n = ([], [], False, 0, len(tokens))
		while i < n:
			tok = tokens[i]
			if 'heredoc' == tok.kind:
				has_hd = True
				i += 1
			elif 'redirect' == tok.kind:
				has_hd = has_hd or tok.value in ('<<', '<<-')
				# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
				nxt = tokens[i + 1] if i + 1 < n and tokens[i + 1].kind in ('word', 'subshell') else None
				redirs.append((tok.value, nxt))
				i += 2 if None is not nxt else 1
			else:
				words.append(tok)
				i += 1
		return (words, redirs, has_hd)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__parse_posix_tail()`
	# @used-by :meth:`CommandParser.__parse_segment()`
	@classmethod
	def __parse_assignment_rhs(cls, raw_cmd: str, seg_parts: tuple[list[ShellToken], list[ShellToken], list[tuple[str, ShellToken | None]], bool], resolver: LocalBindingResolver, ctx: tuple[bool, int, list[int]]) -> list[ParsedInvocation]:
		seg, words, raw_redirs, has_hd = seg_parts
		rhs, is_posix, rhs_src = cls.__extract_rhs_tokens(raw_cmd, seg, words)
		out = cls.__parse_subshell_toks(rhs[:1] if is_posix else rhs, resolver, ctx)
		if is_posix and 1 < len(rhs):
			out.extend(cls.__parse_posix_tail(rhs_src, (rhs[1:], rhs[1:], raw_redirs, has_hd), resolver, ctx))
		else:
			single_call = 1 == len(rhs) and 'word' == rhs[0].kind and '::' in rhs[0].value
			eff = rhs if (not is_posix and ((2 <= len(rhs) and 'word' == rhs[0].kind) or single_call)) else (rhs or words if raw_redirs else [])
			if eff and None is not (inv := cls.__build_from_words(rhs_src, (rhs if is_posix else seg, eff, raw_redirs), resolver, (has_hd, ctx[0]))):
				out.append(inv)
		return out
	# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
	# @used-by :meth:`CommandParser.parse_all()`
	@classmethod
	@lru_cache(maxsize=512)
	def __parse_cached(cls, command: str) -> tuple[ParsedInvocation, ...]:
		# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
		return tuple(cls.__parse_tokens(command, LocalBindingResolver(), is_loop=False, ctx=(0, [cls.__MAX_LOOP_EXPANSIONS])))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__expand_block_bodies()`
	@classmethod
	def __parse_cloned_bodies(cls, bodies: list[str], resolver: LocalBindingResolver, fe_var: str | None, ctx: tuple[bool, int, list[int]]) -> tuple[list[ParsedInvocation], list[LocalBindingResolver]]:
		is_loop, depth, budget = ctx
		base = resolver.without_local_var(fe_var) if None is not fe_var else resolver.clone()
		out, clones = ([], [])
		for body in bodies:
			b_res = base.clone()
			out.extend(cls.__parse_tokens(body, b_res, is_loop=is_loop, ctx=(depth, budget)))
			clones.append(b_res)
		if is_loop and base.evict_changed_from(clones):
			for body in bodies:
				b_res = base.clone()
				out.extend(cls.__parse_tokens(body, b_res, is_loop=True, ctx=(depth, budget)))
				clones.append(b_res)
		return (out, clones)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__parse_assignment_rhs()`
	@classmethod
	def __parse_posix_tail(cls, raw_cmd: str, seg_parts: tuple[list[ShellToken], list[ShellToken], list[tuple[str, ShellToken | None]], bool], resolver: LocalBindingResolver, ctx: tuple[bool, int, list[int]]) -> list[ParsedInvocation]:
		seg, tail, raw_redirs, has_hd = seg_parts
		if 4 > ctx[1] and resolver.clone().consume_assignment(tail):
			r = cls.__parse_assignment_rhs(raw_cmd, (tail, tail, raw_redirs, has_hd), resolver, (ctx[0], ctx[1] + 1, ctx[2]))
		else:
			inv = cls.__build_from_words(raw_cmd, (seg, tail, raw_redirs), resolver, (has_hd, ctx[0]))
			r = [inv] if None is not inv else []
		return r
	# @used-by :meth:`CommandParser.__parse_tokens()`
	@classmethod
	def __parse_segment(cls, raw_cmd: str, seg: list[ShellToken], resolver: LocalBindingResolver, ctx: tuple[bool, int, list[int]]) -> list[ParsedInvocation]:
		words, raw_redirs, has_hd = cls.__partition_redirects(seg)
		if not words:
			r: list[ParsedInvocation] = []
		elif resolver.consume_assignment(words):
			# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
			r = cls.__parse_assignment_rhs(raw_cmd, (seg, words, raw_redirs, has_hd), resolver, ctx)
		else:
			inv = cls.__build_from_words(raw_cmd, (seg, words, raw_redirs), resolver, (has_hd, ctx[0]))
			r = [inv] if None is not inv else []
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__parse_assignment_rhs()`
	@classmethod
	def __parse_subshell_toks(cls, toks: list[ShellToken], resolver: LocalBindingResolver, ctx: tuple[bool, int, list[int]]) -> list[ParsedInvocation]:
		is_loop, depth, budget = ctx
		out: list[ParsedInvocation] = []
		if 4 > depth:
			for tok in toks:
				if 'subshell' == tok.kind and tok.value.strip():
					out.extend(cls.__parse_tokens(tok.value, resolver, is_loop=is_loop, ctx=(depth + 1, budget)))
				elif 'word' == tok.kind and 'single' != tok.quote and -1 != (pos := tok.value.find('$(')):
					sub = [t for t in ShellLexer(tok.value[pos:]).tokenize() if 'subshell' == t.kind]
					out.extend(cls.__parse_subshell_toks(sub, resolver, ctx))
		return out
	# @used-by :meth:`CommandParser.__parse_cached()`
	# @used-by :meth:`CommandParser.__parse_cloned_bodies()`
	# @used-by :meth:`CommandParser.__parse_subshell_toks()`
	# @used-by :meth:`CommandParser.__parse_unrolled_foreach()`
	@classmethod
	def __parse_tokens(cls, raw_cmd: str, resolver: LocalBindingResolver, *, is_loop: bool, ctx: tuple[int, list[int]] | None=None) -> list[ParsedInvocation]:
		depth, budget = ctx if None is not ctx else (0, [cls.__MAX_LOOP_EXPANSIONS])
		out: list[ParsedInvocation] = []
		for seg in ShellLexer(raw_cmd).split_token_segments():
			bodies, seg_loop = cls.__extract_block_bodies(seg)
			if bodies:
				# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
				out.extend(cls.__expand_block_bodies(seg, bodies, resolver, (is_loop or seg_loop, depth, budget)))
			else:
				out.extend(cls.__parse_segment(raw_cmd, seg, resolver, (is_loop, depth, budget)))
		return out
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`CommandParser.__expand_block_bodies()`
	@classmethod
	def __parse_unrolled_foreach(cls, bodies: list[str], fe: tuple[str, list[str]], resolver: LocalBindingResolver, ctx: tuple[int, list[int]]) -> tuple[list[ParsedInvocation], list[LocalBindingResolver]]:
		loop_res, out = (resolver.clone(), [])
		for val in fe[1]:
			loop_res.set_local_var(fe[0], val)
			for body in bodies:
				out.extend(cls.__parse_tokens(body, loop_res, is_loop=True, ctx=ctx))
		return (out, [loop_res])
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
	# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__row_has_passing_prepare()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.__inv_category()`
	# @used-by :meth:`Df.Harness.Tdd.ServiceExempt.ServiceExempt.__is_service_inv()`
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
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__classify_one()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__pull_snapshot_tokens()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.is_clean_emergency_cli()`
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__check_inv()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__deploy_rules_for_cmd()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__is_mutating_inv()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__shell_key()`
	# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__turn_begin_root_arg()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.__infra_subcommand()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__is_ok_cleanup_cmd()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__inv_wrapper_target()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__is_non_test_tool()`
	@classmethod
	def classify_invocation(cls, inv: ParsedInvocation) -> tuple[str, str] | None:
		return cls.__tool_and_subcommand(inv)
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__shell_violates_raw()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__may_touch_turns()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__shell_mutates_journal()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.expand_ps_var_paths()`
	@staticmethod
	def expand_local_vars(command: str) -> str:
		return LocalBindingResolver().expand_text(command)
	# @used-by :meth:`Df.Harness.Git.GitReadAudit.GitReadAudit.__has_opt_locks_env()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCommandGuard.WorktreeCommandGuard.__has_managed_delete()`
	@staticmethod
	def extract_local_bindings(command: str) -> dict[str, dict[str, str]]:
		resolver = LocalBindingResolver()
		for seg in ShellLexer(command).split_token_segments():
			resolver.consume_assignment(seg)
		return {'env': dict(resolver.env_vars), 'local': dict(resolver.local_vars)}
	# @used-by :meth:`Df.Harness.Gate.RecoveryExemptionPolicy.RecoveryExemptionPolicy.is_recovery_command()`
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
	# @used-by unused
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
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__collect_shell_targets()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__eval_ssh()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__eval_ssh_shell()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.classify()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__extract_command_paths()`
	# @used-by :meth:`Df.Harness.Arch.ReviewerCallFilter.ReviewerCallFilter.is_unsafe_reviewer_command()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__shell_violates_raw()`
	# @used-by :meth:`Df.Harness.Aspect.Providers.CommandAstProvider.CommandAstProvider.parse()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.concrete_write_targets()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.unresolved_dynamic_write_targets()`
	# @used-by :meth:`Df.Harness.Gate.BatchSynthesisGate.BatchSynthesisGate.__runs_build_analyses()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.is_clean_emergency_cli()`
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.check()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__worktree_full_suite_deny()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__runs_record_step()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__shell_mutates_journal()`
	# @used-by :meth:`Df.Harness.Gate.LegacyPowerShellGate.LegacyPowerShellGate.__scan_command()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__deploy_rules_for_cmd()`
	# @used-by :meth:`Df.Harness.Gate.ServerHygieneGate.ServerHygieneGate.__is_remote_cmd()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_command()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__resolve_shell_targets()`
	# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.__is_inline_exec()`
	# @used-by :meth:`Df.Harness.Git.GitReadAudit.GitReadAudit.__has_opt_locks_env()`
	# @used-by :meth:`Df.Harness.Git.GitSegmentExtractor.GitSegmentExtractor.extract()`
	# @used-by :meth:`Df.Harness.Git.ShellInspector.ShellInspector.__has_adhoc_http_client()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCommandGuard.WorktreeCommandGuard.__has_managed_delete()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCommandGuard.WorktreeCommandGuard.__has_raw_wt_remove()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__is_harness_cli()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.__is_harness_cli_cmd()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5RequirementChecker.Doc5RequirementChecker.match_excluded_cli()`
	# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__turn_begin_root_arg()`
	# @used-by :meth:`Df.Harness.Issue.RepoInitExtractor.RepoInitExtractor.extract()`
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.__infra_subcommand()`
	# @used-by :meth:`Df.Harness.Perf.TimesheetCommon.TimesheetCommon.classify_command()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__is_ok_cleanup_cmd()`
	# @used-by :meth:`Df.Harness.Receipt.ReceiptEventAdapter.ReceiptEventAdapter.__parse_invs()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__iter_delete_paths()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.__scan_invocations()`
	# @used-by :meth:`Df.Harness.Tdd.EventsExtractor.EventsExtractor.__safe_commit_repo()`
	# @used-by :meth:`Df.Harness.Tdd.ServiceExempt.ServiceExempt.__is_service_command()`
	# @used-by tests/61–80/62.py::T62::t1
	# @used-by tests/61–80/62.py::T62::t15
	@classmethod
	def parse_all(cls, command: str) -> list[ParsedInvocation]:
		# 2026-12-13 "Eliminate redundant OpenCode PreToolUse scanning and outcome regex overhead": https://github.com/dmitry-ai/harness/issues/698
		return list(cls.__parse_cached(str(command or '')))
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.missing_failfast_flag()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.missing_timeout_guard()`
	# @used-by :meth:`Df.Harness.Gate.RecoveryExemptionPolicy.RecoveryExemptionPolicy.is_recovery_command()`
	# @used-by :meth:`Df.Harness.Gate.TurnBeginCommandSpecification.TurnBeginCommandSpecification.__evaluate_answer_cmd()`
	@classmethod
	def parse_first(cls, command: str) -> ParsedInvocation | None:
		invs = cls.parse_all(command)
		return invs[0] if invs else None
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def redirect_targets_with_meta(cls, inv: ParsedInvocation) -> list[tuple[str, str, str, str]]:
		raw_r = cls.__partition_redirects(ShellLexer(inv.raw_segment).tokenize())[1] if inv.redirects else []
		out: list[tuple[str, str, str, str]] = []
		for idx, (op, tgt) in enumerate(inv.redirects):
			rtok = raw_r[idx][1] if idx < len(raw_r) else None
			kind = rtok.kind if None is not rtok else ('subshell' if tgt.startswith(('(', '$(')) else 'word')
			quote = rtok.quote if None is not rtok else ''
			out.append((op, tgt, quote, kind))
		return out
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.unwrap_watchdog_prefix()`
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
