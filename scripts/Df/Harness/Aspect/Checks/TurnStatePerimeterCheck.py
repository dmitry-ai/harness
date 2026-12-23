# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellLexer import ShellLexer
import posixpath
# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
class TurnStatePerimeterCheck:
	ASPECT_ID = 'file3.turn_state_perimeter'
	__CD_EXES = frozenset({'cd', 'chdir', 'push-location', 'pushd', 'set-location', 'sl'})
	__DENY_FILE = 'FILE-3 / FILE-4: Direct file writes or edits inside \ua616/data/turns/** are prohibited; use sanctioned harness.py CLI commands.'
	__DENY_SHELL = 'FILE-3 / FILE-4: Unsanctioned shell mutations targeting \ua616/data/turns/** are prohibited; use sanctioned harness.py CLI commands.'
	__FIND_MUTATING_FLAGS = frozenset({'-delete', '-exec', '-execdir', '-fls', '-fprint', '-fprint0', '-fprintf', '-ok', '-okdir'})
	__GIT_FORBIDDEN_FLAGS = frozenset({'--config-env', '--output', '-c'})
	__GIT_READONLY_SUBS = frozenset({'branch', 'cat-file', 'describe', 'diff', 'log', 'ls-files', 'ls-tree', 'rev-list', 'rev-parse', 'show', 'status', 'tag'})
	__GIT_VAL_FLAGS = frozenset({'--git-dir', '--work-tree', '-C'})
	__HARNESS_SCRIPTS_DIR = Path(__file__).resolve().parents[4]
	__READONLY_EXES = frozenset({'cat', 'dir', 'get-childitem', 'get-content', 'get-item', 'grep', 'head', 'ls', 'rg', 'select-string', 'stat', 'tail', 'test-path', 'type', 'wc'})
	__SAFE_READONLY_EXES = __READONLY_EXES | __CD_EXES
	__SANCTIONED_NAMES = frozenset({'harness.py', 'upwork_project.py'})
	__WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# @used-by :meth:`TurnStatePerimeterCheck.__invs_violate()`
	@staticmethod
	def __advance_cwd(inv: Any, cur_cwd: str) -> str:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		r = cur_cwd
		if exe in TurnStatePerimeterCheck.__CD_EXES:
			tgt = TurnStatePerimeterCheck.__extract_cd_target([str(a) for a in (getattr(inv, 'args', ()) or ())])
			if tgt:
				r = TurnStatePerimeterCheck.__join_norm(cur_cwd, tgt)
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__scan_segments()`
	@staticmethod
	def __advance_seg_cwd(seg: list[Any], cur_cwd: str) -> str:
		words = [str(t.value) for t in seg if 'word' == t.kind]
		r = cur_cwd
		if words and words[0].lower() in TurnStatePerimeterCheck.__CD_EXES:
			tgt = TurnStatePerimeterCheck.__extract_cd_target(words[1:])
			if tgt:
				r = TurnStatePerimeterCheck.__join_norm(cur_cwd, tgt)
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__advance_cwd()`
	# @used-by :meth:`TurnStatePerimeterCheck.__advance_seg_cwd()`
	@staticmethod
	def __extract_cd_target(args: list[str] | tuple[str, ...]) -> str:
		r, take_next = ('', False)
		for arg in args:
			low = arg.lower()
			if take_next:
				r = arg
				break
			if low.startswith(('-path:', '-literalpath:')):
				r = arg.split(':', 1)[1]
				break
			if low in ('-path', '-literalpath'):
				take_next = True
			elif not arg.startswith('-'):
				r = arg
				break
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__is_readonly_inv()`
	@staticmethod
	def __git_readonly_ok(args: tuple[str, ...]) -> bool:
		bad = any((a in TurnStatePerimeterCheck.__GIT_FORBIDDEN_FLAGS or a.startswith(('--output=', '--config-env=', '-c')) for a in args))
		sub, skip = ('', False)
		for arg in args:
			if skip:
				skip = False
			elif arg in TurnStatePerimeterCheck.__GIT_VAL_FLAGS:
				skip = True
			elif not arg.startswith('-'):
				sub = arg.lower()
				break
		return (not bad) and sub in TurnStatePerimeterCheck.__GIT_READONLY_SUBS
	# @used-by :meth:`TurnStatePerimeterCheck.__is_safe_inv()`
	@staticmethod
	def __has_cmd_subst(inv: Any) -> bool:
		return any((TurnStatePerimeterCheck.__tok_has_cmd_subst(t) for t in (getattr(inv, 'tokens', ()) or ())))
	# @used-by :meth:`TurnStatePerimeterCheck.__invs_violate()`
	@staticmethod
	def __has_turns_redirect(inv: Any, eff_cwd: str) -> bool:
		redirects = getattr(inv, 'redirects', ()) or ()
		return any(('>' in str(op) and TurnStatePerimeterCheck.__path_targets_turns(str(tgt), eff_cwd) for op, tgt in redirects))
	# @used-by :meth:`TurnStatePerimeterCheck.__shell_violates_raw()`
	@staticmethod
	def __invs_violate(invs: tuple[Any, ...], cwd: str) -> bool:
		eff_cwd, mentions, unsafe, has_redir = (cwd, False, False, False)
		for inv in invs:
			has_redir = has_redir or TurnStatePerimeterCheck.__has_turns_redirect(inv, eff_cwd)
			mentions = mentions or TurnStatePerimeterCheck.__mentions_turns(inv, eff_cwd)
			unsafe = unsafe or (not TurnStatePerimeterCheck.__is_safe_inv(inv, eff_cwd))
			eff_cwd = TurnStatePerimeterCheck.__advance_cwd(inv, eff_cwd)
		return has_redir or (mentions and unsafe)
	# @used-by :meth:`TurnStatePerimeterCheck.__is_safe_inv()`
	@staticmethod
	def __is_readonly_inv(inv: Any) -> bool:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		raw_args = getattr(inv, 'args', ()) or ()
		args = tuple((str(a) for a in raw_args))
		if 'find' == exe:
			r = not any((a.lower() in TurnStatePerimeterCheck.__FIND_MUTATING_FLAGS for a in args))
		elif 'git' == exe:
			r = TurnStatePerimeterCheck.__git_readonly_ok(args)
		else:
			r = exe in TurnStatePerimeterCheck.__SAFE_READONLY_EXES
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__invs_violate()`
	@staticmethod
	def __is_safe_inv(inv: Any, eff_cwd: str) -> bool:
		return (not TurnStatePerimeterCheck.__has_cmd_subst(inv)) and (TurnStatePerimeterCheck.__is_sanctioned_cli(inv, eff_cwd) or TurnStatePerimeterCheck.__is_readonly_inv(inv))
	# @used-by :meth:`TurnStatePerimeterCheck.__is_safe_inv()`
	@staticmethod
	def __is_sanctioned_cli(inv: Any, eff_cwd: str) -> bool:
		raw_tgt = str(getattr(inv, 'python_target', '') or '').strip().strip('\'"')
		is_py = bool(getattr(inv, 'is_python', False)) and 'script' == getattr(inv, 'python_target_kind', '')
		r = False
		if is_py and raw_tgt:
			cand = Path(raw_tgt)
			try:
				res = (Path(eff_cwd) / cand).resolve() if eff_cwd and (not cand.is_absolute()) else cand.resolve()
			except OSError:
				res = None
			if None is not res and res.name.lower() in TurnStatePerimeterCheck.__SANCTIONED_NAMES:
				r = res.parent == TurnStatePerimeterCheck.__HARNESS_SCRIPTS_DIR or ('scripts' == res.parent.name.lower() and (res.parent / 'Df/Harness/Upwork/CliRunner.py').is_file())
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__advance_cwd()`
	# @used-by :meth:`TurnStatePerimeterCheck.__advance_seg_cwd()`
	# @used-by :meth:`TurnStatePerimeterCheck.__path_targets_turns()`
	@staticmethod
	def __join_norm(base: str, raw: str) -> str:
		val = str(raw or '').strip().strip('\'"').replace('\\', '/')
		b = str(base or '').strip().replace('\\', '/')
		if not val:
			r = b
		elif val.startswith('/') or (2 <= len(val) and ':' == val[1]):
			r = posixpath.normpath(val)
		else:
			r = posixpath.normpath(f'{b}/{val}') if b else posixpath.normpath(val)
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__invs_violate()`
	@staticmethod
	def __mentions_turns(inv: Any, eff_cwd: str) -> bool:
		vals = [str(getattr(inv, 'raw_executable', '') or ''), str(getattr(inv, 'python_target', '') or ''), *(str(a) for a in (getattr(inv, 'args', ()) or ())), *(str(t.value) for t in (getattr(inv, 'tokens', ()) or ()))]
		return TurnStatePerimeterCheck.is_turns_path(eff_cwd) or any((TurnStatePerimeterCheck.__path_targets_turns(v, eff_cwd) for v in vals))
	# @used-by :meth:`TurnStatePerimeterCheck.is_turns_path()`
	@staticmethod
	def __norm_contains_turns(candidate: str) -> bool:
		cleaned = candidate.strip().strip('\'"`()[]{};,')
		if not cleaned:
			r = False
		else:
			norm = posixpath.normpath(cleaned.replace('\\', '/')).lower()
			parts = [p for p in norm.split('/') if p]
			r = any((('\ua616', 'data', 'turns') == tuple(parts[i:i + 3]) for i in range(len(parts) - 2)))
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__has_turns_redirect()`
	# @used-by :meth:`TurnStatePerimeterCheck.__mentions_turns()`
	# @used-by :meth:`TurnStatePerimeterCheck.__seg_token_violates()`
	@staticmethod
	def __path_targets_turns(raw: str, eff_cwd: str) -> bool:
		return TurnStatePerimeterCheck.is_turns_path(raw) or TurnStatePerimeterCheck.is_turns_path(TurnStatePerimeterCheck.__join_norm(eff_cwd, raw))
	# @used-by :meth:`TurnStatePerimeterCheck.__shell_violates_raw()`
	@staticmethod
	def __scan_segments(exp_cmd: str, cwd: str, depth: int) -> bool:
		eff_cwd, r = (cwd, False)
		for seg in ShellLexer(exp_cmd).split_token_segments():
			for idx, tok in enumerate(seg):
				if TurnStatePerimeterCheck.__seg_token_violates(seg, idx, tok, eff_cwd, depth):
					r = True
					break
			if r:
				break
			eff_cwd = TurnStatePerimeterCheck.__advance_seg_cwd(seg, eff_cwd)
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__scan_segments()`
	@staticmethod
	def __seg_token_violates(seg: list[Any], idx: int, tok: Any, eff_cwd: str, depth: int) -> bool:
		r = False
		if tok.kind in ('op', 'redirect') and '>' in tok.value and idx + 1 < len(seg):
			r = TurnStatePerimeterCheck.__path_targets_turns(str(seg[idx + 1].value), eff_cwd)
		elif tok.kind in ('scriptblock', 'subshell') and depth < 4:
			r = TurnStatePerimeterCheck.__shell_violates_raw(str(tok.value), eff_cwd, depth + 1)
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.evaluate()`
	@staticmethod
	def __shell_violates(cmd: str, invocations: tuple[Any, ...], cwd: str) -> bool:
		return TurnStatePerimeterCheck.__shell_violates_raw(cmd, cwd, 0, invocations)
	# @used-by :meth:`TurnStatePerimeterCheck.__seg_token_violates()`
	# @used-by :meth:`TurnStatePerimeterCheck.__shell_violates()`
	@staticmethod
	def __shell_violates_raw(cmd: str, cwd: str, depth: int, pre_invs: tuple[Any, ...] | None = None) -> bool:
		exp_cmd = CommandParser.expand_local_vars(cmd) if cmd else ''
		r = bool(exp_cmd) and TurnStatePerimeterCheck.__scan_segments(exp_cmd, cwd, depth)
		if not r:
			invs = tuple(CommandParser.parse_all(exp_cmd)) if None is pre_invs or exp_cmd != cmd else pre_invs
			r = TurnStatePerimeterCheck.__invs_violate(invs, cwd)
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.is_turns_path()`
	@staticmethod
	def __split_candidates(decoded: str) -> list[str]:
		cands = [decoded]
		for sep in ('"', "'", '`', ' ', '\t', '\n', '(', ')', ',', ';', '='):
			if sep in decoded:
				cands.extend(decoded.split(sep))
		extra: list[str] = []
		for c in cands:
			if c.startswith('-') and ':' in c:
				extra.append(c.split(':', 1)[1])
		return cands + extra
	# @used-by :meth:`TurnStatePerimeterCheck.__has_cmd_subst()`
	@staticmethod
	def __tok_has_cmd_subst(tok: Any) -> bool:
		return tok.kind in ('scriptblock', 'subshell') or ('single' != tok.quote and ('$(' in tok.raw or '`' in tok.raw))
	# @used-by :meth:`Df.Harness.Gate.JournalWriteGate.JournalWriteGate.check()`
	# @used-by :meth:`test_turn_state_perimeter_and_policy_repo.TurnStatePerimeterAndPolicyRepoTests.test_01_file_tools_and_shell_bypasses_into_turns_dir_are_denied()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		name = str(ctx.target.tool_name or '')
		r: tuple[Violation, ...] = ()
		if Stage.PRE_TOOL == ctx.stage:
			if name in TurnStatePerimeterCheck.__WRITE_TOOLS and TurnStatePerimeterCheck.is_turns_path(ctx.target.path):
				r = (Violation(aspect_id=TurnStatePerimeterCheck.ASPECT_ID, rule_ref='FILE-3', message=TurnStatePerimeterCheck.__DENY_FILE),)
			elif 'run_command' == name:
				cmd = str(ctx.tool_args.get('CommandLine') or ctx.tool_args.get('command') or '')
				if TurnStatePerimeterCheck.__shell_violates(cmd, ctx.parsed_commands(), ctx.target.repo_root):
					r = (Violation(aspect_id=TurnStatePerimeterCheck.ASPECT_ID, rule_ref='FILE-3', message=TurnStatePerimeterCheck.__DENY_SHELL),)
		return r
	# @used-by :meth:`TurnStatePerimeterCheck.__mentions_turns()`
	# @used-by :meth:`TurnStatePerimeterCheck.__path_targets_turns()`
	# @used-by :meth:`TurnStatePerimeterCheck.evaluate()`
	@staticmethod
	def is_turns_path(raw: str) -> bool:
		decoded = str(raw or '').replace('\\ua616', '\ua616').replace('\\uA616', '\ua616')
		return '\ua616' in decoded and any((TurnStatePerimeterCheck.__norm_contains_turns(c) for c in TurnStatePerimeterCheck.__split_candidates(decoded)))