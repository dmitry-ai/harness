# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.AnchorSpan import AnchorSpan
from Df.Harness.Command.ShellToken import ShellToken
# 2026-12-07 "Implement Df.Harness.Command dialect shell lexer and CPython CLI parser": https://github.com/dmitry-ai/harness/issues/564
class ShellLexer:
	__BACKTICK_MAP = {'0': '\x00', 'a': '\a', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t', 'v': '\v'}
	__MULTI_OPS = ('&&', '||', '|&')
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	__MULTI_REDIRS = ('2>&1', '1>&2', '&>>', '*>>', '2>>', '1>>', '2>|', '1>|', '<<-', '<<', '>>', '&>', '>|', '*>', '2>', '1>')
	__SEP_OPS = frozenset({';', '&&', '||', '|', '|&', '\n'})
	__WORD_BREAKS = frozenset({' ', '\t', '\r', '\n', ';', '|', '&', '<', '>'})
	# @used-by :func:`Df.Harness.lib.shadow_command._build_command_argv()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__split_op_segments()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__scan_segments()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__extract_rhs_tokens()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_subshell_toks()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.extract_local_bindings()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.mask_inline_code()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.redirect_targets_with_meta()`
	# @used-by :meth:`Df.Harness.Command.GitWriteCommandInspector.GitWriteCommandInspector.extract_git_invocations()`
	# @used-by :meth:`Df.Harness.Command.GitWriteCommandInspector.GitWriteCommandInspector.has_lease_token_injection()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.__extract_foreach_item()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.expand_text()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.extract_foreach_var_name()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.parse_foreach_literal_header()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.__nested_has_dir()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.__top_level_segments()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.__word_nested_has_dir()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.attached_quote()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.split_segments_with_ops()`
	# @used-by :meth:`Df.Harness.Gate.ArchPrepareCommandParser.ArchPrepareCommandParser.__parse_segment()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_dispatch_cmd()`
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__cand_paths_from_cmd()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__is_safe_watchdog_wrap()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__normalize_test_cmd()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__has_raw_journal_redirect()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__legacy_v0_base_cwd()`
	# @used-by :meth:`Df.Harness.Gate.ProtectedPathMutationSpecification.ProtectedPathMutationSpecification.extract_heredocs()`
	# @used-by :meth:`Df.Harness.Gate.ProtectedPathMutationSpecification.ProtectedPathMutationSpecification.has_unsafe_raw_redirect()`
	# @used-by :meth:`Df.Harness.Gate.RecoveryExemptionPolicy.RecoveryExemptionPolicy.is_recovery_command()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_command()`
	# @used-by :meth:`Df.Harness.Gate.TurnBeginCommandSpecification.TurnBeginCommandSpecification.__evaluate_answer_cmd()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__block_touches_cd()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__has_ambiguous_shell_state()`
	# @used-by :meth:`Df.Harness.Git.ShellSegmenter.ShellSegmenter.split()`
	# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__auto_node_spec()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__cmd_worktree_roots()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.extract_cmd_paths()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.mask_quoted()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.__extract_cmd_worktree_ids()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.__iter_git_flag_paths()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.filter_pids_for_user_data_dir()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.select_shortcut_tokens()`
	# @used-by tests/101–120/107.py::T107::t12
	def __init__(self, text: str) -> None:
		self.__text = str(text or '')
	# @used-by :meth:`ShellLexer.tokenize()`
	def __consume_heredocs(self, pos: int, queue: list[tuple[str, bool]], out: list[ShellToken]) -> int:
		text, n = (self.__text, len(self.__text))
		for delim, strip_tabs in queue:
			start = pos
			while pos < n:
				nl = text.find('\n', pos)
				end = n if -1 == nl else nl + 1
				line = text[pos:end].rstrip('\r\n')
				pos = end
				if (line.lstrip('\t') if strip_tabs else line) == delim:
					break
			raw = text[start:pos]
			out.append(ShellToken(raw=raw, value=raw, kind='heredoc', quote='', span=AnchorSpan(start, pos)))
		queue.clear()
		return pos
	# @used-by :meth:`ShellLexer.__step_balanced()`
	# @used-by :meth:`ShellLexer.__step_token()`
	def __here_string_end(self, start: int) -> tuple[int, str] | None:
		text, n = (self.__text, len(self.__text))
		r: tuple[int, str] | None = None
		if start + 2 < n and '@' == text[start] and text[start + 1] in ("'", '"'):
			q = text[start + 1]
			j = start + 2
			while j < n and text[j] in (' ', '\t'):
				j += 1
			if j < n and text[j] in ('\r', '\n'):
				body_start = j + (2 if '\r\n' == text[j:j + 2] else 1)
				r = self.__scan_here_string_close(body_start, q)
		return r
	# @used-by :meth:`ShellLexer.__step_op_or_word()`
	def __queue_heredoc_delim(self, pos: int, strip_tabs: bool, queue: list[tuple[str, bool]]) -> int:
		text, n = (self.__text, len(self.__text))
		while pos < n and text[pos] in (' ', '\t'):
			pos += 1
		start = pos
		while pos < n and text[pos] not in ShellLexer.__WORD_BREAKS:
			pos += 1
		delim = text[start:pos].strip('\'"\\')
		if delim:
			queue.append((delim, strip_tabs))
		return pos
	# @used-by :meth:`ShellLexer.__step_token()`
	def __read_balanced(self, start: int, open_ch: str, close_ch: str, kind: str) -> tuple[ShellToken, int]:
		text, n = (self.__text, len(self.__text))
		i = start + (2 if '$(' == text[start:start + 2] else 1)
		depth = 1
		while i < n and 0 < depth:
			i, depth = self.__step_balanced(i, open_ch, close_ch, depth)
		raw = text[start:i]
		inner = raw[2:-1] if raw.startswith('$(') and raw.endswith(')') else (raw[1:-1] if raw.endswith(close_ch) else raw[1:])
		return (ShellToken(raw=raw, value=inner, kind=kind, quote='', span=AnchorSpan(start, i)), i)
	# @used-by :meth:`ShellLexer.__step_balanced()`
	# @used-by :meth:`ShellLexer.__step_word()`
	def __read_double_quote(self, start: int) -> tuple[str, int]:
		text, n = (self.__text, len(self.__text))
		i, buf = (start + 1, [])
		while i < n:
			done, i = ShellLexer.__step_double_quote(text, i, n, buf)
			if done:
				break
		return (''.join(buf), i)
	# @used-by :meth:`ShellLexer.__step_op_or_word()`
	def __read_op_or_redir(self, start: int) -> tuple[ShellToken, int] | None:
		text = self.__text
		r: tuple[ShellToken, int] | None = None
		for tok in ShellLexer.__MULTI_REDIRS:
			if text.startswith(tok, start):
				r = (ShellToken(raw=tok, value=tok, kind='redirect', quote='', span=AnchorSpan(start, start + len(tok))), start + len(tok))
				break
		if None is r:
			for tok in ShellLexer.__MULTI_OPS:
				if text.startswith(tok, start):
					r = (ShellToken(raw=tok, value=tok, kind='op', quote='', span=AnchorSpan(start, start + len(tok))), start + len(tok))
					break
		if None is r and text[start] in (';', '|', '&', '<', '>'):
			ch = text[start]
			kind = 'redirect' if ch in ('<', '>') else 'op'
			r = (ShellToken(raw=ch, value=ch, kind=kind, quote='', span=AnchorSpan(start, start + 1)), start + 1)
		return r
	# @used-by :meth:`ShellLexer.__step_balanced()`
	# @used-by :meth:`ShellLexer.__step_word()`
	def __read_single_quote(self, start: int) -> tuple[str, int]:
		text, n = (self.__text, len(self.__text))
		i, buf = (start + 1, [])
		while i < n:
			ch = text[i]
			if "'" != ch:
				buf.append(ch)
				i += 1
			elif i + 1 < n and "'" == text[i + 1]:
				buf.append("'")
				i += 2
			else:
				i += 1
				break
		return (''.join(buf), i)
	# @used-by :meth:`ShellLexer.__step_op_or_word()`
	def __read_word(self, start: int) -> tuple[ShellToken, int]:
		text, n = (self.__text, len(self.__text))
		i, parts, quotes = (start, [], set())
		while i < n and text[i] not in ShellLexer.__WORD_BREAKS:
			part, q_kind, i = self.__step_word(i)
			parts.append(part)
			quotes.add(q_kind)
		q = next(iter(quotes)) if 1 == len(quotes) else ('mixed' if quotes else '')
		return (ShellToken(raw=text[start:i], value=''.join(parts), kind='word', quote=q, span=AnchorSpan(start, i)), i)
	# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
	# @used-by :meth:`ShellLexer.__here_string_end()`
	def __scan_here_string_close(self, body_start: int, quote_ch: str) -> tuple[int, str]:
		text, n = (self.__text, len(self.__text))
		closing = f'{quote_ch}@'
		pos, body_end = (body_start, n)
		while pos < n:
			nl = text.find('\n', pos)
			end = n if -1 == nl else nl + 1
			line = text[pos:end].rstrip('\r\n')
			if closing == line or (line.startswith(closing) and line[len(closing)] in (' ', '\t', '|', ';', '&', ')', '}')):
				body_end = pos - (2 if 2 <= pos and '\r\n' == text[pos - 2:pos] else (1 if 1 <= pos and '\n' == text[pos - 1] else 0))
				pos = pos + len(closing)
				break
			pos = end
		return (pos, text[body_start:max(body_start, body_end)])
	# @used-by :meth:`ShellLexer.__read_balanced()`
	def __step_balanced(self, pos: int, open_ch: str, close_ch: str, depth: int) -> tuple[int, int]:
		text = self.__text
		ch = text[pos]
		hs = self.__here_string_end(pos) if '@' == ch else None
		if None is not hs:
			r = (hs[0], depth)
		elif "'" == ch:
			r = (self.__read_single_quote(pos)[1], depth)
		elif '"' == ch:
			r = (self.__read_double_quote(pos)[1], depth)
		# 2026-12-30
		# "Handle POSIX escaped single quotes in ShellLexer":
		# https://github.com/dmitry-ai/harness/issues/1323
		elif "\\'" == text[pos:pos + 2]:
			r = (pos + 2, depth)
		elif open_ch == ch:
			r = (pos + 1, depth + 1)
		elif close_ch == ch:
			r = (pos + 1, depth - 1)
		else:
			r = (pos + 1, depth)
		return r
	# @used-by :meth:`ShellLexer.__step_token()`
	def __step_op_or_word(self, pos: int, queue: list[tuple[str, bool]], out: list[ShellToken]) -> int:
		op_hit = self.__read_op_or_redir(pos)
		if None is not op_hit:
			tok, r = op_hit
			out.append(tok)
			if tok.value in ('<<', '<<-'):
				r = self.__queue_heredoc_delim(r, '<<-' == tok.value, queue)
		else:
			tok, r = self.__read_word(pos)
			out.append(tok)
		return r
	# @used-by :meth:`ShellLexer.tokenize()`
	def __step_token(self, pos: int, queue: list[tuple[str, bool]], out: list[ShellToken]) -> int:
		text = self.__text
		ch = text[pos]
		hs = self.__here_string_end(pos) if '@' == ch else None
		if None is not hs:
			end_pos, body = hs
			out.append(ShellToken(raw=text[pos:end_pos], value=body, kind='here_string', quote='single' if "'" == text[pos + 1] else 'double', span=AnchorSpan(pos, end_pos)))
			r = end_pos
		elif '{' == ch:
			tok, r = self.__read_balanced(pos, '{', '}', 'scriptblock')
			out.append(tok)
		elif '$(' == text[pos:pos + 2] or '(' == ch:
			tok, r = self.__read_balanced(pos, '(', ')', 'subshell')
			out.append(tok)
		else:
			r = self.__step_op_or_word(pos, queue, out)
		return r
	# @used-by :meth:`ShellLexer.__read_word()`
	def __step_word(self, pos: int) -> tuple[str, str, int]:
		text = self.__text
		ch = text[pos]
		if "'" == ch:
			val, nxt = self.__read_single_quote(pos)
			r = (val, 'single', nxt)
		elif '"' == ch:
			val, nxt = self.__read_double_quote(pos)
			r = (val, 'double', nxt)
		elif '`' == ch and pos + 1 < len(text):
			r = (ShellLexer.__BACKTICK_MAP.get(text[pos + 1], text[pos + 1]), '', pos + 2)
		# 2026-12-30
		# "Handle POSIX escaped single quotes in ShellLexer":
		# https://github.com/dmitry-ai/harness/issues/1323
		elif "\\'" == text[pos:pos + 2]:
			r = ("'", 'single', pos + 2)
		else:
			r = (ch, '', pos + 1)
		return r
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__normalize_test_cmd()`
	# @used-by :meth:`Df.Harness.Git.ShellSegmenter.ShellSegmenter.split()`
	def split_segments(self) -> list[str]:
		segs: list[str] = []
		for group in self.split_token_segments():
			s = self.__text[group[0].span.start:group[-1].span.end].strip()
			if s:
				segs.append(s)
		return segs
	# @used-by :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.__scan_segments()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.extract_local_bindings()`
	# @used-by :meth:`Df.Harness.Command.GitWriteCommandInspector.GitWriteCommandInspector.extract_git_invocations()`
	# @used-by :meth:`Df.Harness.Command.GitWriteCommandInspector.GitWriteCommandInspector.has_lease_token_injection()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.expand_text()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.__nested_has_dir()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.__word_nested_has_dir()`
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.__has_raw_journal_redirect()`
	# @used-by :meth:`Df.Harness.Gate.LandedRepoResolutionSpecification.LandedRepoResolutionSpecification.__legacy_v0_base_cwd()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__block_touches_cd()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__has_ambiguous_shell_state()`
	# @used-by :meth:`ShellLexer.split_segments()`
	def split_token_segments(self) -> list[list[ShellToken]]:
		groups: list[list[ShellToken]] = []
		cur: list[ShellToken] = []
		for tok in self.tokenize():
			is_sep = 'op' == tok.kind and (tok.value in ShellLexer.__SEP_OPS or ('&' == tok.value and bool(cur)))
			if is_sep:
				if cur:
					groups.append(cur)
					cur = []
			else:
				cur.append(tok)
		if cur:
			groups.append(cur)
		return groups
	# @used-by :func:`Df.Harness.lib.shadow_command._build_command_argv()`
	# @used-by :meth:`Df.Apps.Magento.Common.MagentoCommandClassifier.MagentoCommandClassifier.__split_op_segments()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__extract_rhs_tokens()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.__parse_subshell_toks()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.mask_inline_code()`
	# @used-by :meth:`Df.Harness.Command.CommandParser.CommandParser.redirect_targets_with_meta()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.__extract_foreach_item()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.extract_foreach_var_name()`
	# @used-by :meth:`Df.Harness.Command.LocalBindingResolver.LocalBindingResolver.parse_foreach_literal_header()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.__top_level_segments()`
	# @used-by :meth:`Df.Harness.Command.ShellCwdTracker.ShellCwdTracker.attached_quote()`
	# @used-by :meth:`Df.Harness.Command.ShellLoopExpander.ShellLoopExpander.split_segments_with_ops()`
	# @used-by :meth:`Df.Harness.Gate.ArchPrepareCommandParser.ArchPrepareCommandParser.__parse_segment()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_dispatch_cmd()`
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__cand_paths_from_cmd()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__is_safe_watchdog_wrap()`
	# @used-by :meth:`Df.Harness.Gate.FailfastGate.FailfastGate.__normalize_test_cmd()`
	# @used-by :meth:`Df.Harness.Gate.ProtectedPathMutationSpecification.ProtectedPathMutationSpecification.extract_heredocs()`
	# @used-by :meth:`Df.Harness.Gate.ProtectedPathMutationSpecification.ProtectedPathMutationSpecification.has_unsafe_raw_redirect()`
	# @used-by :meth:`Df.Harness.Gate.RecoveryExemptionPolicy.RecoveryExemptionPolicy.is_recovery_command()`
	# @used-by :meth:`Df.Harness.Gate.SubprocessHygienePreToolGate.SubprocessHygienePreToolGate.__check_command()`
	# @used-by :meth:`Df.Harness.Gate.TurnBeginCommandSpecification.TurnBeginCommandSpecification.__evaluate_answer_cmd()`
	# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__auto_node_spec()`
	# @used-by :meth:`Df.Harness.Receipt.AuxTddReceiptAdapter.AuxTddReceiptAdapter.__cmd_worktree_roots()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.extract_cmd_paths()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.mask_quoted()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.__extract_cmd_worktree_ids()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeScope.WorktreeScope.__iter_git_flag_paths()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.filter_pids_for_user_data_dir()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.select_shortcut_tokens()`
	# @used-by :meth:`ShellLexer.split_token_segments()`
	# @used-by tests/101–120/107.py::T107::t12
	def tokenize(self) -> list[ShellToken]:
		text, n = (self.__text, len(self.__text))
		i, out, heredocs = (0, [], [])
		while i < n:
			ch = text[i]
			if ch in (' ', '\t', '\r'):
				i += 1
			elif '\n' == ch:
				out.append(ShellToken(raw='\n', value='\n', kind='op', quote='', span=AnchorSpan(i, i + 1)))
				i = self.__consume_heredocs(i + 1, heredocs, out) if heredocs else i + 1
			elif '#' == ch:
				nl = text.find('\n', i)
				i = n if -1 == nl else nl
			else:
				i = self.__step_token(i, heredocs, out)
		return out
	# @used-by :meth:`ShellLexer.__read_double_quote()`
	@staticmethod
	def __step_double_quote(text: str, pos: int, length: int, buf: list[str]) -> tuple[bool, int]:
		ch = text[pos]
		done = False
		if '"' == ch:
			if pos + 1 < length and '"' == text[pos + 1]:
				buf.append('"')
				nxt = pos + 2
			else:
				done, nxt = (True, pos + 1)
		elif '`' == ch and pos + 1 < length:
			buf.append(ShellLexer.__BACKTICK_MAP.get(text[pos + 1], text[pos + 1]))
			nxt = pos + 2
		elif '\\' == ch and pos + 1 < length and text[pos + 1] in ('"', '\\'):
			nxt = ShellLexer.__step_dq_backslash(text, pos, length, buf)
		else:
			buf.append(ch)
			nxt = pos + 1
		return (done, nxt)
	# @used-by :meth:`ShellLexer.__step_double_quote()`
	@staticmethod
	def __step_dq_backslash(text: str, pos: int, length: int, buf: list[str]) -> int:
		nxt = text[pos + 1]
		if '"' == nxt:
			buf.append('"')
			r = pos + 2
		elif '\\' == nxt and pos + 2 < length and '"' == text[pos + 2]:
			buf.append('\\')
			r = pos + 2
		else:
			buf.append('\\')
			r = pos + 1
		return r
