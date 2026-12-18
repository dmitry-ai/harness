# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity":
# https://github.com/dmitry-ai/harness/issues/778
from __future__ import annotations
from dataclasses import replace
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
from Df.Harness.Command.ShellToken import ShellToken
class LegacyPowerShellGate:
	NAME = 'EXEC-1-LEGACY-POWERSHELL-GATE'
	PRIORITY = 42
	TOOLS = frozenset({'run_command'})
	__BASH_EXES = frozenset({'bash', 'sh', 'zsh'})
	__LEGACY_EXES = frozenset({'powershell', 'powershell_ise'})
	__PWSH_STOP = frozenset({'-e', '-ea', '-ec', '-enc', '-encodedarguments', '-encodedcommand', '-f', '-file'})
	__PWSH_VALUE = frozenset({'-configurationfile', '-configurationname', '-custompipename', '-ep', '-executionpolicy', '-if', '-inputformat', '-of', '-outputformat', '-settingsfile', '-w', '-wd', '-windowstyle', '-workingdirectory'})
	__SCRIPTBLOCK_EXES = frozenset({'%', '&', '.', '?', 'foreach', 'foreach-object', 'icm', 'invoke-command', 'invoke-expression', 'measure-command', 'sajb', 'start-job', 'start-threadjob', 'where', 'where-object'})
	__SHELL_EXES = frozenset({'bash', 'cmd', 'pwsh', 'sh', 'zsh'})
	__START_EXES = frozenset({'saps', 'start', 'start-process'})
	__START_TARGET_FLAGS = frozenset({'-filepath', '-path', '-pspath'})
	__START_VALUE = frozenset({'-args', '-argumentlist', '-credential', '-environment', '-redirectstandarderror', '-redirectstandardinput', '-redirectstandardoutput', '-rse', '-rsi', '-rso', '-runas', '-verb', '-windowstyle', '-workingdirectory'})
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_segment()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_start()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_tokens()`
	# @used-by :meth:`LegacyPowerShellGate.__check_invocation()`
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	# @used-by :meth:`LegacyPowerShellGate.__check_start_target()`
	# @used-by :meth:`LegacyPowerShellGate.__deny_start()`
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
			nested = cls.__extract_bash_cmd(inv.args) if exe in cls.__BASH_EXES else cls.__extract_pwsh_cmd(inv)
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
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_start()`
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	# @used-by :meth:`LegacyPowerShellGate.__check_start_target()`
	@classmethod
	def __deny_start(cls, raw_exe: str, target: str) -> str | None:
		return f'EXEC-1: Explicit legacy Windows PowerShell 5.1 launch via {raw_exe} ({target}) is prohibited; use Cygwin bash.exe or PowerShell 7 (pwsh.exe).' if target and cls.__is_legacy_token(cls.__basename(target), target) else None
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	@staticmethod
	def __extract_bash_cmd(args: tuple[str, ...]) -> str:
		idx, saw_c = (0, False)
		while idx < len(args) and 2 <= len(args[idx]) and args[idx].startswith('-') and '--' != args[idx]:
			tok = args[idx]
			if tok in ('--init-file', '--rcfile', '-o', '-O'):
				idx += 2
			else:
				saw_c, idx = (saw_c or ((not tok.startswith('--')) and 'c' in tok[1:]), idx + 1)
		idx += int(idx < len(args) and '--' == args[idx])
		return args[idx] if saw_c and idx < len(args) else ''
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
	# @used-by :meth:`LegacyPowerShellGate.__check_nested()`
	@classmethod
	def __extract_pwsh_cmd(cls, inv: ParsedInvocation) -> str:
		args, r, idx, n = (inv.args, '', 0, len(inv.args))
		while idx < n and args[idx].startswith('-') and '--' != args[idx]:
			head, sep, inline = args[idx].partition(':')
			low = head.lower()
			if low in cls.__PWSH_STOP:
				break
			if low in ('-c', '-command', '-cwa', '-commandwithargs'):
				r = inline if sep else ((args[idx + 1] if idx + 1 < n else '') if low in ('-cwa', '-commandwithargs') else ' '.join((t.value for t in inv.tokens[idx + 2:])))
				break
			idx += 1 + int(low in cls.__PWSH_VALUE and (not sep))
		return r
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_segment()`
	# @used-by :meth:`LegacyPowerShellGate.__check_cmd_tokens()`
	# @used-by :meth:`LegacyPowerShellGate.__check_invocation()`
	# @used-by :meth:`LegacyPowerShellGate.__deny_start()`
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
	# @used-by :func:`agent_tools.gates.legacy_powershell.check()`
	# @used-by :meth:`test_legacy_powershell_gate.LegacyPowerShellGateTests.test_01_denies_explicit_and_standard_wrapped_legacy_powershell()`
	# @used-by :meth:`test_legacy_powershell_gate.LegacyPowerShellGateTests.test_02_allows_pwsh_bash_and_non_executable_mentions()`
	# @used-by :meth:`test_legacy_powershell_gate.LegacyPowerShellGateTests.test_06_depth_bound_terminates_without_recursion_error()`
	# @used-by :meth:`test_legacy_powershell_gate.LegacyPowerShellGateTests.test_07_cmd_and_start_preserve_resolved_tokens_and_quoting()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		cmd = (args or {}).get('CommandLine') if 'run_command' == name else None
		return self.check_command(str(cmd)) if cmd else None
	# @used-by :meth:`Df.Harness.Gate.RulesAuditChecker.RulesAuditChecker.__check_code_snippet()`
	# @used-by :meth:`LegacyPowerShellGate.check()`
	@classmethod
	def check_command(cls, cmd: str) -> str | None:
		return cls.__scan_command(str(cmd), 8) if cmd else None
