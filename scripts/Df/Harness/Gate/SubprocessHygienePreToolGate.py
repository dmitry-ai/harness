# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-31
# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
# https://github.com/dmitry-ai/harness/issues/1552
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
class SubprocessHygienePreToolGate:
	NAME = 'SUBPROCESS-HYGIENE-GATE'
	PRIORITY = 125
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	TOOLS = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
	__PWSH_REDIRECT_OPS = frozenset({'*>', '*>>', '1>', '1>>', '2>', '2>>', '>', '>>'})
	__RESERVED_DEVICES = frozenset({'aux', 'com1', 'com2', 'com3', 'com4', 'com5', 'com6', 'com7', 'com8', 'com9', 'con', 'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9', 'nul', 'prn'})
	# @used-by :func:`agent_tools.gates.subprocess_hygiene.check()`
	# @used-by :func:`agent_tools.subprocess_hygiene_gate.evaluate_pre_tool_use_subprocess_hygiene()`
	# @used-by tests/21–40/23.py::T23::t2
	# @used-by tests/21–40/23.py::T23::t3
	# @used-by tests/21–40/23.py::T23::t4
	# @used-by tests/221–240/228.py::T228::t1
	# @used-by tests/221–240/228.py::T228::t2
	# @used-by tests/221–240/228.py::T228::t3
	# @used-by tests/221–240/228.py::T228::t4
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | dict | None:
		# 2026-12-31
		# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
		# https://github.com/dmitry-ai/harness/issues/1552
		if ShellCallNormalizer.is_shell_tool(name):
			norm = ShellCallNormalizer.normalize_args(name, args or {})
			cmd = str(norm.get('CommandLine') or '')
			r: str | dict | None = self.__check_shell(name, args or {}, cmd) if '>' in cmd else None
		elif name in ('write_file', 'edit_file'):
			r = self.__check_write(name, args, payload)
		else:
			r = None
		return r
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_shell()`
	@staticmethod
	def __apply_edits(cmd: str, edits: list[tuple[int, int, str]]) -> str | None:
		ordered = sorted(dict.fromkeys(edits), key=lambda e: (e[0], e[1]))
		valid = all((0 <= s <= e <= len(cmd) for s, e, _ in ordered)) and all((ordered[i][1] <= ordered[i + 1][0] for i in range(len(ordered) - 1)))
		r: str | None = None
		if valid:
			out = cmd
			for start, end, repl in reversed(ordered):
				out = f'{out[:start]}{repl}{out[end:]}'
			r = out
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__redirect_target_tok()`
	@staticmethod
	def __bash_combined_target(tokens: list, idx: int) -> tuple[str, object | None]:
		r: tuple[str, object | None] = ('', None)
		if '>' == tokens[idx].value and idx + 2 < len(tokens) and 'op' == tokens[idx + 1].kind and '&' == tokens[idx + 1].value and 'word' == tokens[idx + 2].kind:
			cand = str(tokens[idx + 2].value)
			if cand and (not cand.isdigit()) and '-' != cand:
				r = ('>&', tokens[idx + 2])
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_nested()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_tokens()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__scan_top_tokens()`
	@classmethod
	def __check_command(cls, cmd: str, depth: int=4, *, allow_nul: bool=False) -> str | None:
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Command.ShellLexer import ShellLexer
		r = cls.__check_tokens(ShellLexer(cmd).tokenize(), depth, allow_nul=allow_nul)
		if None is r and 0 < depth:
			for inv in CommandParser.parse_all(cmd):
				r = cls.__check_nested(inv, depth - 1)
				if None is not r:
					break
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_command()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_shell()`
	@classmethod
	def __check_nested(cls, inv, depth: int) -> str | None:
		from Df.Harness.Command.NestedShellExtractor import NestedShellExtractor
		exe = str(inv.executable or '').lower()
		# 2026-12-31
		# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
		# https://github.com/dmitry-ai/harness/issues/1552
		allow_nul = 'cmd' == exe
		if exe in NestedShellExtractor.BASH_EXES:
			cmds = [NestedShellExtractor.extract_bash_cmd(inv.args)]
		elif 'pwsh' == exe:
			cmds = [NestedShellExtractor.extract_pwsh_cmd(inv)]
		elif allow_nul:
			cmds = [NestedShellExtractor.extract_cmd_payload(inv)]
		elif inv.is_python and 'inline_code' == inv.python_target_kind:
			cmds = NestedShellExtractor.extract_python_subprocess_cmds(inv.python_target)
		else:
			cmds = []
		r: str | None = None
		for sub in cmds:
			if sub and None is not (r := cls.__check_command(sub, depth, allow_nul=allow_nul)):
				break
		return r
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :meth:`SubprocessHygienePreToolGate.check()`
	@classmethod
	def __check_shell(cls, name: str, args: dict, cmd: str) -> str | dict | None:
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Command.ShellLexer import ShellLexer
		is_bash = 'bash' == name
		sink = '/dev/null' if is_bash else '$null'
		deny, edits = cls.__scan_top_tokens(cmd, ShellLexer(cmd).tokenize(), is_bash=is_bash, sink=sink)
		if None is deny:
			for inv in CommandParser.parse_all(cmd):
				deny = cls.__check_nested(inv, 3)
				if None is not deny:
					break
		if None is not deny:
			r: str | dict | None = deny
		elif edits:
			rew = cls.__apply_edits(cmd, edits)
			r = cls.__deny_msg('>', 'nul') if None is rew else {'advisory': {'hint': f'Rewrote Windows >nul redirection to {sink}; use {sink} directly.', 'rule_id': cls.NAME}, 'decision': 'allow', 'overwrite': {ShellCallNormalizer.primary_cmd_key(args): rew}, 'reason': f'[HARNESS HINT] ({cls.NAME}): Rewrote Windows >nul redirection to {sink}; use {sink} directly.'}
		else:
			r = None
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_command()`
	@classmethod
	def __check_tokens(cls, tokens: list, depth: int, *, allow_nul: bool=False) -> str | None:
		r: str | None = None
		for idx, tok in enumerate(tokens):
			op, tgt_tok = cls.__redirect_target_tok(tokens, idx)
			tgt = str(tgt_tok.value) if None is not tgt_tok else ''
			if tgt and cls.__is_reserved_device_target(tgt, allow_nul=allow_nul):
				r = cls.__deny_msg(op, tgt)
				break
			if tok.kind in ('scriptblock', 'subshell') and 0 < depth and tok.value.strip():
				r = cls.__check_command(tok.value, depth - 1, allow_nul=allow_nul)
				if None is not r:
					break
		return r
	# @used-by :meth:`SubprocessHygienePreToolGate.check()`
	@staticmethod
	def __check_write(name: str, args: dict, payload: dict | None) -> str | None:
		from Df.Harness.Gate.CodeSizeAnalyzer import CodeSizeAnalyzer
		from Df.Harness.Gate.SubprocessHygieneChecker import SubprocessHygieneChecker
		from Df.Harness.Tdd.Enforcement import Enforcement
		r: str | None = None
		resolved = CodeSizeAnalyzer.resolve_python_target(args, payload or {})
		if None is not resolved:
			repo_root, target, rel = resolved
			if SubprocessHygieneChecker.is_target(rel):
				_, new_text, _, _ = Enforcement.compute_edited_content(name, args, target)
				if None is not new_text:
					errs = SubprocessHygieneChecker(rel, new_text, baseline_source=Enforcement.git_head_text(repo_root, rel)).check()
					r = '; '.join(errs[:3]) if errs else None
		return r
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_shell()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_tokens()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__scan_top_tokens()`
	@staticmethod
	def __deny_msg(op: str, tgt: str) -> str:
		return f'SUBPROCESS-HYGIENE: Output redirection ({op}{tgt}) targets Windows reserved device name; use /dev/null in Cygwin bash or $null in PowerShell 7 and isolate live probes inside <project>/ꘖ/data/scratch/.'
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :meth:`SubprocessHygienePreToolGate.__scan_top_tokens()`
	@classmethod
	def __is_rewritable_nul(cls, cmd: str, op: str, tgt_tok, *, is_bash: bool) -> bool:
		sp = getattr(tgt_tok, 'span', None)
		raw_val = str(tgt_tok.value).strip().strip('\'"').lower()
		op_ok = is_bash or op in cls.__PWSH_REDIRECT_OPS
		return 'nul' == raw_val and op_ok and None is not sp and 0 <= sp.start <= sp.end <= len(cmd) and cmd[sp.start:sp.end] == tgt_tok.raw
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_tokens()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__scan_top_tokens()`
	@classmethod
	def __is_reserved_device_target(cls, target: str, *, allow_nul: bool=False) -> bool:
		norm = str(target or '').strip().strip('\'"').replace('\\', '/')
		r = False
		if norm and (not norm.startswith('$')) and (not norm.lower().startswith('/dev/')):
			leaf = norm.rsplit('/', 1)[-1].lower()
			leaf = leaf[2:] if 2 <= len(leaf) and leaf[0].isalpha() and ':' == leaf[1] else leaf
			word = leaf.split(None, 1)[0] if leaf else ''
			stem = word.split(':', 1)[0].split('.', 1)[0]
			# 2026-12-31
			# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
			# https://github.com/dmitry-ai/harness/issues/1552
			r = stem in cls.__RESERVED_DEVICES and (not (allow_nul and 'nul' == norm.lower()))
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_tokens()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__scan_top_tokens()`
	@classmethod
	def __redirect_target_tok(cls, tokens: list, idx: int) -> tuple[str, object | None]:
		tok, r = (tokens[idx], ('', None))
		if 'redirect' == tok.kind and '>' in tok.value and ('>&' not in tok.value):
			nxt = tokens[idx + 1] if idx + 1 < len(tokens) else None
			if None is not nxt and 'word' == nxt.kind and (not str(nxt.value).startswith('&')):
				r = (tok.value, nxt)
			else:
				r = cls.__bash_combined_target(tokens, idx)
		return r
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_shell()`
	@classmethod
	def __scan_top_tokens(cls, cmd: str, tokens: list, *, is_bash: bool, sink: str) -> tuple[str | None, list[tuple[int, int, str]]]:
		deny, edits = (None, [])
		for idx, tok in enumerate(tokens):
			op, tgt_tok = cls.__redirect_target_tok(tokens, idx)
			if None is not tgt_tok and cls.__is_reserved_device_target(str(tgt_tok.value)):
				if cls.__is_rewritable_nul(cmd, op, tgt_tok, is_bash=is_bash):
					edits.append((tgt_tok.span.start, tgt_tok.span.end, sink))
				else:
					deny = cls.__deny_msg(op, str(tgt_tok.value))
					break
			elif tok.kind in ('scriptblock', 'subshell') and tok.value.strip():
				deny = cls.__check_command(tok.value, 3)
				if None is not deny:
					break
		return (deny, edits)