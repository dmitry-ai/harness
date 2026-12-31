# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity":
# https://github.com/dmitry-ai/harness/issues/778
from __future__ import annotations
from dataclasses import replace
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
# 2026-12-31
# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
# https://github.com/dmitry-ai/harness/issues/1513
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Command.ShellToken import ShellToken
class LegacyPowerShellGate:
	NAME = 'EXEC-1-LEGACY-POWERSHELL-GATE'
	PRIORITY = 42
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	TOOLS = ShellCallNormalizer.SHELL_TOOLS
	__BASH_EXES = frozenset({'bash', 'sh', 'zsh'})
	__LEGACY_EXES = frozenset({'powershell', 'powershell_ise'})
	__PS_STOP_PREFIXES = (('command', 1), ('encodedcommand', 2), ('file', 1))
	__PS_VAL_PREFIXES = (('configurationfile', 3), ('configurationname', 3), ('encodedarguments', 8), ('executionpolicy', 2), ('inputformat', 2), ('outputformat', 1), ('windowstyle', 1), ('workingdirectory', 2))
	__PS_WINPS_PREFIXES = (('importsystemmodules', 3), ('psconsolefile', 2), ('version', 1))
	__SCRIPTBLOCK_EXES = frozenset({'%', '&', '.', '?', 'foreach', 'foreach-object', 'icm', 'invoke-command', 'invoke-expression', 'measure-command', 'sajb', 'start-job', 'start-threadjob', 'where', 'where-object'})
	__SHELL_EXES = frozenset({'bash', 'cmd', 'pwsh', 'sh', 'zsh'})
	__START_EXES = frozenset({'saps', 'start', 'start-process'})
	__START_TARGET_FLAGS = frozenset({'-filepath', '-path', '-pspath'})
	__START_VALUE = frozenset({'-args', '-argumentlist', '-credential', '-environment', '-redirectstandarderror', '-redirectstandardinput', '-redirectstandardoutput', '-rse', '-rsi', '-rso', '-runas', '-verb', '-windowstyle', '-workingdirectory'})
	# @used-by :func:`agent_tools.gates.legacy_powershell.check()`
	# @used-by tests/201–220/216.py::T216::t1
	# @used-by tests/201–220/216.py::T216::t2
	# @used-by tests/201–220/216.py::T216::t3
	# @used-by tests/201–220/216.py::T216::t6
	# @used-by tests/21–40/23.py::T23::t4
	def check(self, name: str, args: dict, payload: dict | None=None) -> dict | str | None:
		# 2026-12-31
		# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
		# https://github.com/dmitry-ai/harness/issues/1513
		cmd = ShellCallNormalizer.extract_command(args) if ShellCallNormalizer.is_shell_tool(name) else ''
		err = self.check_command(cmd) if cmd else None
		if None is err:
			r: dict | str | None = None
		else:
			rewritten = self.__rewrite_command(cmd)
			if None is rewritten:
				r = err
			else:
				hint = 'Rewrote legacy powershell invocation to pwsh.exe -NoProfile; invoke pwsh.exe directly.'
				r = {'advisory': {'hint': hint, 'rule_id': self.NAME}, 'decision': 'allow', 'overwrite': {'CommandLine': rewritten}, 'reason': f'[HARNESS HINT] ({self.NAME}): {hint}'}
		return r
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__classify_ps_flag()`
	@staticmethod
	def __any_prefix(body: str, specs: tuple[tuple[str, int], ...]) -> bool:
		return any((min_len <= len(body) <= len(full) and full.startswith(body) for full, min_len in specs))
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_segment()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_start()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_tokens()`
	# @used-by :meth:`LegacyPowerShellGate.__check_invocation()`
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	# @used-by :meth:`LegacyPowerShellGate.__check_start_target()`
	# @used-by :meth:`LegacyPowerShellGate.__deny_start()`
	# @used-by :meth:`LegacyPowerShellGate.__inv_rewrite_edits()`
	# @used-by :meth:`LegacyPowerShellGate.__is_literal_ps_tok()`
	@staticmethod
	def __basename(tok: str) -> str:
		norm = str(tok or '').replace('\\', '/').lower().rsplit('/', 1)[-1]
		norm = norm[2:] if 2 <= len(norm) and norm[0].isalpha() and ':' == norm[1] else norm
		return norm[:-4] if norm.endswith('.exe') else norm
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	@classmethod
	def __check_cmd(cls, inv: ParsedInvocation, depth: int) -> str | None:
		args, r, idx = (inv.args, None, 0)
		while idx < len(args) and args[idx].lower() not in ('/c', '/k', '/r'):
			idx += 1
		tail = inv.tokens[idx + 2:]
		if 1 == len(tail):
			for seg in cls.__split_cmd_segments(tail[0].value):
				r = cls.__check_cmd_segment(seg, depth)
				if None is not r:
					break
		elif tail:
			r = cls.__check_cmd_tokens(inv, tail, depth)
		return r
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd()`
	@classmethod
	def __check_cmd_segment(cls, seg: str, depth: int) -> str | None:
		tok, quoted, rest = cls.__next_word(seg.lstrip(' \t@'))
		r: str | None = None
		if tok:
			base = cls.__basename(tok)
			if cls.__is_legacy_token(base, tok):
				r = f'EXEC-1: Explicit legacy Windows PowerShell 5.1 invocation ({tok}) is prohibited; use Cygwin bash.exe or PowerShell 7 (pwsh.exe).'
			elif 0 < depth and (not quoted) and 'call' == base:
				r = cls.__check_cmd_segment(rest, depth - 1)
			elif 'start' == base:
				r = cls.__check_cmd_start(tok, rest, depth)
			elif 0 < depth and base in cls.__SHELL_EXES:
				r = cls.__scan_command(seg.lstrip(' \t@'), depth - 1)
		return r
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_segment()`
	@classmethod
	def __check_cmd_start(cls, raw_exe: str, rest: str, depth: int) -> str | None:
		cur, target, orig_cmd, saw_title = (rest, '', '', False)
		while cur.strip():
			tok, quoted, nxt = cls.__next_word(cur)
			if (not quoted) and tok.startswith('/'):
				cur = cls.__next_word(nxt)[2] if tok.lower() in ('/d', '/affinity', '/node') else nxt
			elif (quoted or '' == tok) and (not saw_title) and nxt.strip():
				saw_title, cur = (True, nxt)
			else:
				target, orig_cmd = (tok, cur.lstrip(' \t'))
				break
		return cls.__deny_start(raw_exe, target) or (cls.__scan_command(orig_cmd, depth - 1) if 0 < depth and target and cls.__basename(target) in cls.__SHELL_EXES else None)
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd()`
	@classmethod
	def __check_cmd_tokens(cls, inv: ParsedInvocation, toks: tuple[ShellToken, ...], depth: int) -> str | None:
		r: str | None = None
		if toks:
			tok = toks[0]
			no_ws = tok.quote in ('', 'single', 'double') and ' ' not in tok.value and '\t' not in tok.value
			first = tok.value.lstrip('@') if no_ws or tok.raw.startswith('@') else tok.value
			base = cls.__basename(first)
			if cls.__is_legacy_token(base, first):
				r = f'EXEC-1: Explicit legacy Windows PowerShell 5.1 invocation ({first}) is prohibited; use Cygwin bash.exe or PowerShell 7 (pwsh.exe).'
			elif 0 < depth and no_ws and first.lower() in ('', 'call'):
				r = cls.__check_cmd_tokens(inv, toks[1:], depth - 1)
			elif 'start' == base:
				r = cls.__check_start_tokens(inv, first, toks[1:], depth)
			elif 0 < depth and base in cls.__SHELL_EXES:
				r = cls.__check_nested(cls.__sub_invocation(inv, toks, base, first), depth - 1)
		return r
	# @used-by :meth:`LegacyPowerShellGate.__scan_command()`
	@classmethod
	def __check_invocation(cls, inv: ParsedInvocation, depth: int) -> str | None:
		return f'EXEC-1: Explicit legacy Windows PowerShell 5.1 invocation ({inv.raw_executable or inv.executable}) is prohibited; use Cygwin bash.exe or PowerShell 7 (pwsh.exe).' if cls.__is_legacy_token(cls.__basename(inv.executable), inv.raw_executable) else (cls.__check_nested(inv, depth - 1) if 0 < depth else None)
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_tokens()`
	# @used-by :meth:`LegacyPowerShellGate.__check_invocation()`
	# @used-by :meth:`LegacyPowerShellGate.__check_start_target()`
	@classmethod
	def __check_nested(cls, inv: ParsedInvocation, depth: int) -> str | None:
		exe, r = (cls.__basename(inv.executable), None)
		if 'cmd' == exe:
			r = cls.__check_cmd(inv, depth)
		elif exe in cls.__START_EXES:
			is_cmd = 'start' == exe and 2 <= len(inv.tokens) and ('' == inv.tokens[1].value or inv.tokens[1].raw.startswith('/'))
			r = cls.__check_start_tokens(inv, inv.raw_executable, inv.tokens[1:], depth) if is_cmd else cls.__deny_start(inv.raw_executable, cls.__extract_ps_start_target(inv.tokens[1:]))
		elif exe in cls.__BASH_EXES or 'pwsh' == exe:
			# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
			from Df.Harness.Command.NestedShellExtractor import NestedShellExtractor
			nested = NestedShellExtractor.extract_bash_cmd(inv.args) if exe in cls.__BASH_EXES else NestedShellExtractor.extract_pwsh_cmd(inv)
			r = cls.__scan_command(nested, depth) if nested else None
		return r or cls.__check_scriptblocks(inv, depth)
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	@classmethod
	def __check_scriptblocks(cls, inv: ParsedInvocation, depth: int) -> str | None:
		r, exec_all, has_call = (None, inv.executable in cls.__SCRIPTBLOCK_EXES, any(('call_op' == w.kind for w in inv.wrappers)))
		for idx, tok in enumerate(inv.tokens):
			if 'scriptblock' == tok.kind and (has_call if 0 == idx else exec_all) and tok.value.strip():
				r = cls.__scan_command(tok.value, depth)
				if None is not r:
					break
		return r
	# @used-by :meth:`LegacyPowerShellGate.__check_start_tokens()`
	@classmethod
	def __check_start_target(cls, inv: ParsedInvocation, raw_exe: str, sub: tuple[ShellToken, ...], depth: int) -> str | None:
		target = sub[0].value if sub else ''
		return cls.__deny_start(raw_exe, target) or (cls.__check_nested(cls.__sub_invocation(inv, sub, cls.__basename(target), target), depth - 1) if 0 < depth and target and cls.__basename(target) in cls.__SHELL_EXES else None)
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_tokens()`
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	@classmethod
	def __check_start_tokens(cls, inv: ParsedInvocation, raw_exe: str, toks: tuple[ShellToken, ...], depth: int) -> str | None:
		idx, n, saw_title, r = (0, len(toks), False, None)
		while idx < n and None is r:
			tok = toks[idx]
			plain = tok.quote in ('', 'single', 'double')
			has_ws = plain and (' ' in tok.value or '\t' in tok.value)
			if plain and idx + 1 < n and ('' == tok.value or (has_ws and (not saw_title))):
				saw_title, idx = (True, idx + 1)
			elif plain and (not has_ws) and tok.value.startswith('/'):
				is_val = tok.value.lower() in ('/d', '/affinity', '/node')
				r = cls.__check_start_target(inv, raw_exe, toks[idx + 1:], depth) if 'double' == tok.quote and (not saw_title) and is_val else None
				idx += 2 if is_val else 1
			elif 'double' == tok.quote and (not saw_title) and idx + 1 < n:
				r, saw_title, idx = (cls.__check_start_target(inv, raw_exe, toks[idx:], depth), True, idx + 1)
			else:
				r = cls.__check_start_target(inv, raw_exe, toks[idx:], depth)
				break
		return r
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__token_kind()`
	@classmethod
	def __classify_ps_flag(cls, body: str) -> str:
		if cls.__any_prefix(body, cls.__PS_WINPS_PREFIXES):
			r = 'winps'
		elif body in ('e', 'ec') or cls.__any_prefix(body, cls.__PS_STOP_PREFIXES):
			r = 'stop'
		elif 3 <= len(body) <= 9 and 'noprofile'.startswith(body):
			r = 'nop'
		elif body in ('ea', 'ep', 'if', 'of', 'wd') or cls.__any_prefix(body, cls.__PS_VAL_PREFIXES):
			r = 'val'
		else:
			r = ''
		return r
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_start()`
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	# @used-by :meth:`LegacyPowerShellGate.__check_start_target()`
	@classmethod
	def __deny_start(cls, raw_exe: str, target: str) -> str | None:
		return f'EXEC-1: Explicit legacy Windows PowerShell 5.1 launch via {raw_exe} ({target}) is prohibited; use Cygwin bash.exe or PowerShell 7 (pwsh.exe).' if target and cls.__is_legacy_token(cls.__basename(target), target) else None
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__token_kind()`
	@staticmethod
	def __extract_ps_flag(tok: str) -> str:
		r = ''
		if 2 <= len(tok) and tok[0] in ('-', '/') and '-' != tok[1]:
			head = tok[1:].split(':', 1)[0]
			r = head.lower() if head else ''
		return r
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	@classmethod
	def __extract_ps_start_target(cls, toks: tuple[object, ...]) -> str:
		first_pos, named, idx, n = ('', '', 0, len(toks))
		while idx < n and (not named):
			raw, val = (toks[idx].raw, toks[idx].value)
			if raw.startswith('-') and 2 <= len(val):
				head, sep, inline = val.lower().partition(':')
				if head in cls.__START_TARGET_FLAGS:
					named = val.partition(':')[2] if sep and inline else (toks[idx + 1].value if idx + 1 < n else '')
				idx += 1 + int((head in cls.__START_TARGET_FLAGS or head in cls.__START_VALUE) and not (sep and inline))
			else:
				first_pos, idx = (first_pos or val, idx + 1)
		return named or first_pos
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__rewrite_command()`
	@classmethod
	def __inv_rewrite_edits(cls, inv: ParsedInvocation, cmd: str) -> tuple[bool, list[tuple[int, int, str]]]:
		base = cls.__basename(inv.executable)
		if not cls.__is_legacy_token(base, inv.raw_executable):
			r: tuple[bool, list[tuple[int, int, str]]] = (True, [])
		elif inv.is_inside_loop or (not inv.tokens) or len(inv.tokens) != 1 + len(inv.args) or (not cls.__is_literal_ps_tok(inv.tokens[0], cmd)):
			r = (False, [])
		else:
			compat, has_nop, pos_idx = cls.__scan_ps_startup(inv.args)
			ptok = inv.tokens[1 + pos_idx] if compat and 0 <= pos_idx else None
			if (not compat) or (None is not ptok and (not cls.__tok_anchored(ptok, cmd))):
				r = (False, [])
			else:
				edits = [(inv.tokens[0].span.start, inv.tokens[0].span.end, 'pwsh.exe' if has_nop else 'pwsh.exe -NoProfile')]
				if None is not ptok:
					edits.append((ptok.span.start, ptok.span.start, '-Command '))
				r = (True, edits)
		return r
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__inv_rewrite_edits()`
	@classmethod
	def __is_literal_ps_tok(cls, tok: ShellToken, cmd: str) -> bool:
		raw = tok.raw
		unq = raw[1:-1] if tok.quote in ('single', 'double') and 2 <= len(raw) else raw
		plain = not any((ch in unq for ch in '$%`'))
		return cls.__tok_anchored(tok, cmd) and plain and 'powershell' == cls.__basename(unq)
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_segment()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_tokens()`
	# @used-by :meth:`LegacyPowerShellGate.__check_invocation()`
	# @used-by :meth:`LegacyPowerShellGate.__deny_start()`
	# @used-by :meth:`LegacyPowerShellGate.__inv_rewrite_edits()`
	@classmethod
	def __is_legacy_token(cls, exe: str, raw_exe: str) -> bool:
		norm = str(raw_exe or '').replace('\\', '/').lower()
		return (not norm.endswith('/')) and (exe in cls.__LEGACY_EXES or 'windowspowershell/v1.0' in norm or norm.endswith('/powershell.exe') or norm.endswith('/powershell_ise.exe'))
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_segment()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_start()`
	@staticmethod
	def __next_word(text: str) -> tuple[str, bool, str]:
		s = text.lstrip(' \t')
		if s.startswith('"'):
			end = s.find('"', 1)
			r = (s[1:end], True, s[end + 1:]) if -1 != end else (s[1:], True, '')
		else:
			idx = next((i for i, c in enumerate(s) if c in ' \t'), len(s))
			r = (s[:idx], False, s[idx:])
		return r
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.check()`
	@classmethod
	def __rewrite_command(cls, cmd: str) -> str | None:
		edits: list[tuple[int, int, str]] = []
		ok = True
		for inv in CommandParser.parse_all(cmd):
			inv_ok, inv_edits = cls.__inv_rewrite_edits(inv, cmd)
			if not inv_ok:
				ok = False
				break
			edits.extend(inv_edits)
		ordered = sorted(edits)
		non_overlap = all((a[1] <= b[0] and a[:2] != b[:2] for a, b in zip(ordered, ordered[1:])))
		out = cmd
		if ok and ordered and non_overlap:
			for start, end, rep in reversed(ordered):
				out = f'{out[:start]}{rep}{out[end:]}'
		return out if ok and ordered and non_overlap and None is cls.check_command(out) else None
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_segment()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_start()`
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	# @used-by :meth:`LegacyPowerShellGate.__check_scriptblocks()`
	# @used-by :meth:`LegacyPowerShellGate.check_command()`
	@classmethod
	def __scan_command(cls, cmd: str, depth: int) -> str | None:
		r: str | None = None
		for inv in CommandParser.parse_all(cmd):
			r = cls.__check_invocation(inv, depth)
			if None is not r:
				break
		return r
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__inv_rewrite_edits()`
	@classmethod
	def __scan_ps_startup(cls, args: tuple[str, ...]) -> tuple[bool, bool, int]:
		i, n, compat, has_nop, pos_idx = (0, len(args), True, False, -1)
		while i < n:
			kind = cls.__token_kind(args[i])
			if kind in ('dash', 'pos', 'stop', 'winps'):
				compat = kind in ('pos', 'stop')
				pos_idx = i if 'pos' == kind else -1
				break
			has_nop = has_nop or 'nop' == kind
			i += 1 + int('val' == kind)
		return (compat, has_nop, pos_idx)
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd()`
	@staticmethod
	def __split_cmd_segments(payload: str) -> list[str]:
		segs, cur, in_dq = ([], [], False)
		for ch in payload:
			if '"' == ch:
				in_dq = not in_dq
				cur.append(ch)
			elif (not in_dq) and ch in '&|\r\n':
				s = ''.join(cur).strip()
				segs.append(s) if s else None
				cur = []
			else:
				cur.append(ch)
		s = ''.join(cur).strip()
		return segs + [s] if s else segs
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_tokens()`
	# @used-by :meth:`LegacyPowerShellGate.__check_start_target()`
	@staticmethod
	def __sub_invocation(inv: ParsedInvocation, toks: tuple[ShellToken, ...], base: str, first: str) -> ParsedInvocation:
		return replace(inv, tokens=toks, argv=(first, *(t.value for t in toks[1:])), args=tuple((t.value for t in toks[1:])), executable=base, raw_executable=first, wrappers=(), env_overrides=(), redirects=())
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__inv_rewrite_edits()`
	# @used-by :meth:`LegacyPowerShellGate.__is_literal_ps_tok()`
	@staticmethod
	def __tok_anchored(tok: ShellToken, cmd: str) -> bool:
		s, e = (tok.span.start, tok.span.end)
		return 0 <= s < e <= len(cmd) and cmd[s:e] == tok.raw
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`LegacyPowerShellGate.__scan_ps_startup()`
	@classmethod
	def __token_kind(cls, tok: str) -> str:
		if tok in ('-', '--'):
			r = 'dash'
		else:
			body = cls.__extract_ps_flag(tok)
			if not body:
				r = 'pos'
			else:
				k = cls.__classify_ps_flag(body)
				r = '' if 'val' == k and ':' in tok else k
		return r
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.__check_code_snippet()`
	# @used-by :meth:`LegacyPowerShellGate.__rewrite_command()`
	# @used-by :meth:`LegacyPowerShellGate.check()`
	# @used-by tests/201–220/216.py::T216::t1
	@classmethod
	def check_command(cls, cmd: str) -> str | None:
		return cls.__scan_command(str(cmd), 8) if cmd else None
