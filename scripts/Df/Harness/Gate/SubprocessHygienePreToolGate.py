# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
class SubprocessHygienePreToolGate:
	NAME = 'SUBPROCESS-HYGIENE-GATE'
	PRIORITY = 125
	TOOLS = frozenset({'write_file', 'edit_file', 'run_command'})
	__RESERVED_DEVICES = frozenset({'aux', 'com1', 'com2', 'com3', 'com4', 'com5', 'com6', 'com7', 'com8', 'com9', 'con', 'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9', 'nul', 'prn'})
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__redirect_target()`
	@staticmethod
	def __bash_combined_target(tokens: list, idx: int) -> tuple[str, str]:
		r = ('', '')
		if '>' == tokens[idx].value and idx + 2 < len(tokens) and 'op' == tokens[idx + 1].kind and '&' == tokens[idx + 1].value and 'word' == tokens[idx + 2].kind:
			cand = str(tokens[idx + 2].value)
			if cand and (not cand.isdigit()) and '-' != cand:
				r = ('>&', cand)
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_nested()`
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_tokens()`
	# @used-by :meth:`SubprocessHygienePreToolGate.check()`
	@classmethod
	def __check_command(cls, cmd: str, depth: int=4) -> str | None:
		from Df.Harness.Command.CommandParser import CommandParser
		from Df.Harness.Command.ShellLexer import ShellLexer
		r = cls.__check_tokens(ShellLexer(cmd).tokenize(), depth)
		if None is r and 0 < depth:
			for inv in CommandParser.parse_all(cmd):
				r = cls.__check_nested(inv, depth - 1)
				if None is not r:
					break
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_command()`
	@classmethod
	def __check_nested(cls, inv, depth: int) -> str | None:
		from Df.Harness.Command.NestedShellExtractor import NestedShellExtractor
		exe = str(inv.executable or '').lower()
		cmds: list[str] = []
		if exe in NestedShellExtractor.BASH_EXES:
			cmds.append(NestedShellExtractor.extract_bash_cmd(inv.args))
		elif 'pwsh' == exe:
			cmds.append(NestedShellExtractor.extract_pwsh_cmd(inv))
		elif 'cmd' == exe:
			cmds.append(NestedShellExtractor.extract_cmd_payload(inv))
		elif inv.is_python and 'inline_code' == inv.python_target_kind:
			cmds.extend(NestedShellExtractor.extract_python_subprocess_cmds(inv.python_target))
		r: str | None = None
		for sub in cmds:
			if sub:
				r = cls.__check_command(sub, depth)
				if None is not r:
					break
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_command()`
	@classmethod
	def __check_tokens(cls, tokens: list, depth: int) -> str | None:
		r: str | None = None
		for idx, tok in enumerate(tokens):
			op, tgt = cls.__redirect_target(tokens, idx)
			if tgt and cls.__is_reserved_device_target(tgt):
				r = f'SUBPROCESS-HYGIENE: Output redirection ({op}{tgt}) targets Windows reserved device name; use /dev/null in Cygwin bash or $null in PowerShell 7 and isolate live probes inside <project>/\ua616/data/scratch/.'
				break
			if tok.kind in ('scriptblock', 'subshell') and 0 < depth and tok.value.strip():
				r = cls.__check_command(tok.value, depth - 1)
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
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_tokens()`
	@classmethod
	def __is_reserved_device_target(cls, target: str) -> bool:
		norm = str(target or '').strip().strip('\'"').replace('\\', '/')
		r = False
		if norm and (not norm.startswith('$')) and (not norm.lower().startswith('/dev/')):
			leaf = norm.rsplit('/', 1)[-1].lower()
			leaf = leaf[2:] if 2 <= len(leaf) and leaf[0].isalpha() and ':' == leaf[1] else leaf
			word = leaf.split(None, 1)[0] if leaf else ''
			stem = word.split(':', 1)[0].split('.', 1)[0]
			r = stem in cls.__RESERVED_DEVICES
		return r
	# 2026-12-21 "Isolate live shell probe working directory from workspace root": https://github.com/dmitry-ai/harness/issues/782
	# @used-by :meth:`SubprocessHygienePreToolGate.__check_tokens()`
	@classmethod
	def __redirect_target(cls, tokens: list, idx: int) -> tuple[str, str]:
		tok, r = (tokens[idx], ('', ''))
		if 'redirect' == tok.kind and '>' in tok.value and ('>&' not in tok.value):
			nxt = tokens[idx + 1] if idx + 1 < len(tokens) else None
			if None is not nxt and 'word' == nxt.kind and (not str(nxt.value).startswith('&')):
				r = (tok.value, str(nxt.value))
			else:
				r = cls.__bash_combined_target(tokens, idx)
		return r
	# @used-by :func:`agent_tools.gates.subprocess_hygiene.check()`
	# @used-by :func:`agent_tools.subprocess_hygiene_gate.evaluate_pre_tool_use_subprocess_hygiene()`
	# @used-by :meth:`test_df_harness_s11_wave2b_gate.DfHarnessS11Wave2bGateTests.test_gate_thin_pretool_shims_and_checkers()`
	# @used-by :meth:`test_subprocess_hygiene_run_command_nul.SubprocessHygieneRunCommandNulTests.test_01_denies_reserved_device_name_redirects_on_run_command()`
	# @used-by :meth:`test_subprocess_hygiene_run_command_nul.SubprocessHygieneRunCommandNulTests.test_02_allows_safe_null_sinks_and_non_redirect_mentions()`
	# @used-by :meth:`test_subprocess_hygiene_run_command_nul.SubprocessHygieneRunCommandNulTests.test_05_r1_audit_vectors_fd_dups_quoted_pwsh_and_python_subprocess()`
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		if 'run_command' == name:
			cmd = str((args or {}).get('CommandLine') or '')
			r = self.__check_command(cmd) if '>' in cmd else None
		elif name in ('write_file', 'edit_file'):
			r = self.__check_write(name, args, payload)
		else:
			r = None
		return r