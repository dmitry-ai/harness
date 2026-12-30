# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
# 2026-12-30
# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
# protected paths":
# https://github.com/dmitry-ai/harness/issues/1364
from Df.Harness.Gate.ProtectedPathMutationSpecification import ProtectedPathMutationSpecification
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# 2026-12-07 "Implement PytestReceiptPlugin and migrate remaining command consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class JournalWriteGate:
	NAME = 'FILE-3-JOURNAL-GATE'
	PRIORITY = 50
	TOOLS = frozenset({'run_command', 'write_file', 'edit_file'})
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	__CD_EXES = frozenset({'cd', 'chdir', 'push-location', 'pushd', 'set-location', 'sl'})
	__DIR_KINDS = frozenset({'req', 'res', '\u227a', '\u227b'})
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	__DYN_REDIR_CHARS = '$%`*?[{'
	__HARNESS_SCRIPTS_DIR = Path(__file__).resolve().parents[3]
	__JOURNAL_ROOTS = frozenset({'\ua66e', '\ua66em'})
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	__PLAIN_PATH_EXES = frozenset({'cp', 'git', 'ls', 'mkdir', 'move-item', 'mv', 'rename-item', 'stat'})
	__SANCTIONED_SCRIPTS = frozenset({'df_github_issue.py', 'harness.py', 'upwork_project.py', 'validate_links.py'})
	__SHELL_WRAPPER_EXES = frozenset({'bash', 'dash', 'sh', 'zsh'})
	# @used-by :func:`agent_tools.gates.journal_write.check()`
	# @used-by tests/161–180/177.py::T177::t1
	# @used-by tests/161–180/177.py::T177::t4
	# @used-by tests/161–180/177.py::T177::t6
	# @used-by tests/161–180/177.py::T177::t7
	# @used-by tests/181–200/183.py::T183::t1
	# @used-by tests/181–200/183.py::T183::t10
	# @used-by tests/181–200/183.py::T183::t11
	# @used-by tests/181–200/183.py::T183::t3
	# @used-by tests/181–200/183.py::T183::t6
	# @used-by tests/181–200/183.py::T183::t7
	# @used-by tests/181–200/183.py::T183::t8
	# @used-by tests/181–200/183.py::T183::t9
	# @used-by tests/21–40/36.py::T36::t14
	# @used-by tests/21–40/36.py::T36::t16
	# @used-by tests/41–60/42.py::T42::t15
	# @used-by tests/41–60/42.py::T42::t16
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r = None
		safe_args = args or {}
		cwd_raw = str((payload or {}).get('cwd') or '')
		if name in ('write_file', 'edit_file'):
			if JournalWriteGate.__file_targets_journal(safe_args, cwd_raw):
				r = 'FILE-3 / FILE-4: Direct write_file or edit_file to journal req/res (or \u227b/\u227a) files is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
		elif 'run_command' == name:
			cmd = str(safe_args.get('CommandLine') or safe_args.get('command', ''))
			if JournalWriteGate.__runs_record_step(cmd):
				r = 'FILE-3 / FILE-4: Executing record_step.py is prohibited; use harness.py answer-prepare to record primary responses with answer-groups receipts.'
			# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
			elif JournalWriteGate.__shell_mutates_journal(cmd, cwd_raw):
				r = 'FILE-3 / FILE-4: Unsanctioned shell mutations targeting journal (\ua66e / \ua66eM) req/res (or \u227b/\u227a) files are prohibited; use harness.py answer-prepare.'
		# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
		if None is not r and JournalWriteGate.__policy_allows_journal(name, safe_args, payload):
			r = None
		if None is r and JournalWriteGate.__may_touch_turns(name, safe_args, payload):
			r = JournalWriteGate.__check_turn_perimeter(name, safe_args, payload)
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__pipelines_mutate_journal()`
	# @used-by :meth:`JournalWriteGate.__wrapper_mentions_journal()`
	@staticmethod
	def __advance_cwd(inv, cur_cwd: str) -> str:
		exe = str(getattr(inv, 'executable', '') or '').lower()
		r = cur_cwd
		if exe in JournalWriteGate.__CD_EXES:
			tgt = JournalWriteGate.__extract_cd_target(tuple((str(a) for a in (getattr(inv, 'args', ()) or ()))))
			if tgt:
				r = JournalWriteGate.__join_norm(cur_cwd, tgt)
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`JournalWriteGate.check()`
	# @uses :meth:`Df.Harness.Aspect.Checks.TurnStatePerimeterCheck.TurnStatePerimeterCheck.evaluate()`
	@staticmethod
	def __check_turn_perimeter(name: str, args: dict, payload: dict | None) -> str | None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eff_payload = {**(payload or {}), 'toolCall': {'args': args, 'name': name}}
		tgt, ctx = StageAdapter.for_pre_tool(eff_payload, surface='shell' if 'run_command' == name else None)
		pol = StageAdapter.resolve_policy_for_pre_tool(eff_payload, target_path=tgt.path or None)
		if pol.grants_aspect('gate.journal_write', tgt.surface):
			r: str | None = None
		else:
			viols = GateEngine(AspectCatalog.sub_registry(('file3.turn_state_perimeter',))).evaluate(Stage.PRE_TOOL, tgt, ctx, pol)['violations']
			r = viols[0].message if viols else None
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__advance_cwd()`
	# @used-by :meth:`JournalWriteGate.__has_raw_journal_redirect()`
	@staticmethod
	def __extract_cd_target(args: tuple[str, ...]) -> str:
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
	# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
	# @used-by :meth:`JournalWriteGate.__may_touch_turns()`
	@staticmethod
	def __extract_path_blob(args: dict, cwd_raw: str) -> str:
		p_raw = next((str(args[k]) for k in ('Path', 'TargetFile', 'AbsolutePath', 'path') if args.get(k)), '')
		res = p_raw
		if p_raw:
			try:
				cand = Path(p_raw)
				res = str((Path(cwd_raw) / cand).resolve() if cwd_raw and (not cand.is_absolute()) else cand.resolve())
			except OSError:
				res = p_raw
		return f'{p_raw} {res} {cwd_raw}'
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __file_targets_journal(args: dict, cwd_raw: str) -> bool:
		p_raw = next((str(args[k]) for k in ('Path', 'TargetFile', 'AbsolutePath', 'path') if args.get(k)), '')
		cands: list[str] = []
		if p_raw:
			cands.extend((JournalWriteGate.__norm_path(p_raw), JournalWriteGate.__join_norm(cwd_raw, p_raw)))
			try:
				cp = Path(p_raw)
				cands.append(str((Path(cwd_raw) / cp).resolve() if cwd_raw and (not cp.is_absolute()) else cp.resolve()))
			except OSError:
				pass
		return any((JournalWriteGate.__is_journal_path(c) for c in cands if c))
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`JournalWriteGate.__pipelines_mutate_journal()`
	# @used-by :meth:`JournalWriteGate.__seg_has_unsafe_redir()`
	# @used-by :meth:`JournalWriteGate.__wrapper_mentions_journal()`
	@staticmethod
	def __has_raw_journal_redirect(exp: str, cwd_raw: str, depth: int = 0) -> bool:
		from Df.Harness.Command.ShellLexer import ShellLexer
		# 2026-12-30
		# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1429
		eff_cwd, r = (cwd_raw, 4 <= depth)
		for seg in ([] if r else ShellLexer(exp).split_token_segments()):
			if JournalWriteGate.__seg_has_unsafe_redir(seg, eff_cwd, depth):
				r = True
				break
			words = [str(t.value) for t in seg if 'word' == t.kind]
			if words and words[0].lower() in JournalWriteGate.__CD_EXES and (tgt := JournalWriteGate.__extract_cd_target(tuple(words[1:]))):
				eff_cwd = JournalWriteGate.__join_norm(eff_cwd, tgt)
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__pipelines_mutate_journal()`
	# @used-by :meth:`JournalWriteGate.__wrapper_mentions_journal()`
	@staticmethod
	def __inv_mentions_journal(inv, eff_cwd: str, depth: int=0) -> bool:
		# 2026-12-30
		# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1429
		if JournalWriteGate.__text_mentions_journal(eff_cwd):
			r = True
		elif JournalWriteGate.__is_plain_path_inv(inv):
			vals = [str(getattr(inv, 'raw_executable', '') or ''), *(str(a) for a in (getattr(inv, 'args', ()) or ()))]
			r = any((JournalWriteGate.__path_targets_journal(v, eff_cwd, split_spaces=False) for v in vals))
		elif 3 > depth and None is not (inner := JournalWriteGate.__unwrap_plain_wrapper(inv)):
			r = JournalWriteGate.__wrapper_mentions_journal(inner, eff_cwd, depth)
		else:
			vals = [str(getattr(inv, 'raw_segment', '') or ''), str(getattr(inv, 'raw_executable', '') or ''), str(getattr(inv, 'python_target', '') or ''), *(str(a) for a in (getattr(inv, 'args', ()) or ())), *(str(t.value) for t in (getattr(inv, 'tokens', ()) or ()))]
			r = any((JournalWriteGate.__path_targets_journal(v, eff_cwd) for v in vals))
		return r
	# @used-by :meth:`JournalWriteGate.__is_journal_path()`
	@staticmethod
	def __is_bucket(seg: str) -> bool:
		parts = seg.replace('\u2013', '-').split('-')
		return 2 == len(parts) and all((p.isdigit() for p in parts))
	# @used-by :meth:`JournalWriteGate.__file_targets_journal()`
	# @used-by :meth:`JournalWriteGate.__is_journal_target()`
	@staticmethod
	def __is_journal_path(raw_path: str) -> bool:
		# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
		parts = [p for p in JournalWriteGate.__norm_path(raw_path).lower().split('/') if p]
		r, idx = (False, next((i for i in range(len(parts) - 1, -1, -1) if parts[i] in JournalWriteGate.__JOURNAL_ROOTS), -1))
		if 0 <= idx and parts[-1].endswith('.md'):
			rest = parts[idx + 1:-1]
			if 1 <= len(rest) and rest[0] in JournalWriteGate.__DIR_KINDS:
				tail = rest[1:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
			elif 2 <= len(rest) and rest[1] in JournalWriteGate.__DIR_KINDS:
				tail = rest[2:]
				r = (not tail) or (1 == len(tail) and JournalWriteGate.__is_bucket(tail[0]))
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__text_mentions_journal()`
	@staticmethod
	def __is_journal_target(raw_path: str) -> bool:
		norm = JournalWriteGate.__norm_path(raw_path).lower()
		if not norm:
			r = False
		elif JournalWriteGate.__is_journal_path(norm):
			r = True
		else:
			parts = [p for p in norm.split('/') if p]
			r = bool(parts) and (parts[-1] in JournalWriteGate.__JOURNAL_ROOTS or any((parts[i] in JournalWriteGate.__JOURNAL_ROOTS and any((p in JournalWriteGate.__DIR_KINDS for p in parts[i + 1:i + 3])) for i in range(len(parts) - 1))))
		return r
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	# @used-by :meth:`JournalWriteGate.__is_plain_path_inv()`
	@staticmethod
	def __is_plain_git_mv(args: tuple[str, ...]) -> bool:
		i = 0
		while i < len(args) and ('--no-optional-locks' == args[i] or ('-C' == args[i] and i + 1 < len(args))):
			i += 1 if '--no-optional-locks' == args[i] else 2
		return i < len(args) and 'mv' == args[i]
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	# @used-by :meth:`JournalWriteGate.__inv_mentions_journal()`
	@staticmethod
	def __is_plain_path_inv(inv) -> bool:
		exe, args, raw_seg = (str(getattr(inv, 'executable', '') or '').lower(), tuple((str(a) for a in (getattr(inv, 'args', ()) or ()))), str(getattr(inv, 'raw_segment', '') or ''))
		has_blk = any((t.kind in ('here_string', 'heredoc', 'scriptblock', 'subshell') for t in (getattr(inv, 'tokens', ()) or ())))
		return exe in JournalWriteGate.__PLAIN_PATH_EXES and ('git' != exe or JournalWriteGate.__is_plain_git_mv(args)) and (not getattr(inv, 'has_heredoc', False)) and (not getattr(inv, 'env_overrides', ())) and (not getattr(inv, 'wrappers', ())) and (not getattr(inv, 'redirects', ())) and (not has_blk) and ('$' not in raw_seg) and ('`' not in raw_seg)
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__pipelines_mutate_journal()`
	@staticmethod
	def __is_safe_journal_inv(inv, eff_cwd: str, heredocs: tuple[str, ...] = ()) -> bool:
		# 2026-12-30
		# "Extract ProtectedPathMutationSpecification to admit read-only shell and Python inspection on
		# protected paths":
		# https://github.com/dmitry-ai/harness/issues/1364
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		chk_inv = JournalWriteGate.__strip_non_journal_redirects(inv, eff_cwd)
		return (not ProtectedPathMutationSpecification.has_unsafe_shell_meta(chk_inv, allow_git_write=True, heredocs=heredocs)) and (JournalWriteGate.__is_sanctioned_cli(chk_inv, eff_cwd) or ProtectedPathMutationSpecification.is_readonly_invocation(chk_inv, allow_git_write=True, heredocs=heredocs))
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`JournalWriteGate.__seg_has_unsafe_redir()`
	# @used-by :meth:`JournalWriteGate.__strip_non_journal_redirects()`
	@staticmethod
	def __is_safe_non_journal_redir(op: str, tgt: str, eff_cwd: str) -> bool:
		benign = op in ('2>&1', '1>&2') or (op.endswith('>&') and tgt in ('1', '2')) or tgt.lower() in ('&1', '&2', '/dev/null', '$null')
		return ('>' not in op) or benign or (bool(tgt) and (not any((c in tgt for c in JournalWriteGate.__DYN_REDIR_CHARS))) and (not JournalWriteGate.__path_targets_journal(tgt, eff_cwd)))
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__is_safe_journal_inv()`
	@staticmethod
	def __is_sanctioned_cli(inv, eff_cwd: str) -> bool:
		raw_tgt = str(getattr(inv, 'python_target', '') or '').strip().strip('\'"')
		is_py = bool(getattr(inv, 'is_python', False)) and 'script' == getattr(inv, 'python_target_kind', '')
		r = False
		if is_py and raw_tgt:
			cand = Path(raw_tgt)
			try:
				res = (Path(eff_cwd) / cand).resolve() if eff_cwd and (not cand.is_absolute()) else cand.resolve()
			except OSError:
				res = None
			if None is not res and res.name.lower() in JournalWriteGate.__SANCTIONED_SCRIPTS:
				r = res.parent == JournalWriteGate.__HARNESS_SCRIPTS_DIR or ('scripts' == res.parent.name.lower() and (res.parent / 'Df/Harness/Upwork/CliRunner.py').is_file())
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__advance_cwd()`
	# @used-by :meth:`JournalWriteGate.__file_targets_journal()`
	# @used-by :meth:`JournalWriteGate.__has_raw_journal_redirect()`
	# @used-by :meth:`JournalWriteGate.__path_targets_journal()`
	@staticmethod
	def __join_norm(base: str, raw: str) -> str:
		import posixpath
		val = str(raw or '').strip().strip('\'"').replace('\\', '/')
		b = str(base or '').strip().replace('\\', '/')
		if not val:
			r = b
		elif val.startswith('/') or (2 <= len(val) and ':' == val[1]):
			r = posixpath.normpath(val)
		else:
			r = posixpath.normpath(f'{b}/{val}') if b else posixpath.normpath(val)
		return r
	# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __may_touch_turns(name: str, args: dict, payload: dict | None) -> bool:
		cwd_raw = str((payload or {}).get('cwd') or '')
		if 'run_command' == name:
			raw = str(args.get('CommandLine') or args.get('command', ''))
			exp = CommandParser.expand_local_vars(raw) if '$' in raw else raw
			blob = f'{raw} {exp} {cwd_raw}'.lower()
		else:
			blob = JournalWriteGate.__extract_path_blob(args, cwd_raw).lower()
		return '\ua616' in blob or '\\ua616' in blob
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__file_targets_journal()`
	# @used-by :meth:`JournalWriteGate.__is_journal_path()`
	# @used-by :meth:`JournalWriteGate.__is_journal_target()`
	@staticmethod
	def __norm_path(raw: str) -> str:
		import posixpath
		cleaned = str(raw or '').strip().strip('\'"`()[]{};,').replace('\\', '/')
		return posixpath.normpath(cleaned) if cleaned else ''
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__inv_mentions_journal()`
	# @used-by :meth:`JournalWriteGate.__is_safe_non_journal_redir()`
	# @used-by :meth:`JournalWriteGate.__pipelines_mutate_journal()`
	@staticmethod
	def __path_targets_journal(raw: str, eff_cwd: str, *, split_spaces: bool=True) -> bool:
		# 2026-12-30
		# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1429
		return JournalWriteGate.__text_mentions_journal(raw, split_spaces=split_spaces) or JournalWriteGate.__text_mentions_journal(JournalWriteGate.__join_norm(eff_cwd, raw), split_spaces=split_spaces)
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`JournalWriteGate.__shell_mutates_journal()`
	@staticmethod
	def __pipelines_mutate_journal(exp: str, cwd_raw: str) -> bool:
		hdocs = ProtectedPathMutationSpecification.extract_heredocs(exp)
		eff_cwd, any_m, any_u, r = (cwd_raw, False, False, JournalWriteGate.__has_raw_journal_redirect(exp, cwd_raw))
		for grp in ([] if r else ProtectedPathMutationSpecification.group_pipelines(exp, tuple(CommandParser.parse_all(exp)))):
			grp_m, grp_u, grp_r = (False, False, False)
			for inv in grp:
				grp_r = grp_r or any(('>' in str(op) and JournalWriteGate.__path_targets_journal(str(tgt), eff_cwd) for op, tgt in (getattr(inv, 'redirects', ()) or ())))
				grp_m = grp_m or JournalWriteGate.__inv_mentions_journal(inv, eff_cwd) or (bool(getattr(inv, 'has_heredoc', False)) and JournalWriteGate.__text_mentions_journal(exp))
				grp_u = grp_u or (not JournalWriteGate.__is_safe_journal_inv(inv, eff_cwd, hdocs))
				eff_cwd = JournalWriteGate.__advance_cwd(inv, eff_cwd)
			any_m, any_u = (any_m or grp_m, any_u or grp_u)
			if grp_r or (grp_m and grp_u) or (any_m and any_u):
				r = True
				break
		return r
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __policy_allows_journal(name: str, args: dict, payload: dict | None) -> bool:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eff_payload = {**(payload or {}), 'toolCall': {'args': args, 'name': name}}
		tgt, _ = StageAdapter.for_pre_tool(eff_payload, surface='shell' if 'run_command' == name else None)
		pol = StageAdapter.resolve_policy_for_pre_tool(eff_payload, target_path=tgt.path or None)
		return pol.is_unrestricted() or pol.grants_aspect('gate.journal_write', tgt.surface) or pol.grants_aspect('file3.journal_required', tgt.surface)
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __runs_record_step(cmd: str) -> bool:
		r = False
		for inv in CommandParser.parse_all(cmd):
			if 'git' == inv.executable and inv.args and 'rm' == inv.args[0].lower():
				continue
			tgt = inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable
			if 'record_step.py' == Path(str(tgt or '').replace('\\', '/')).name.lower():
				r = True
				break
		return r
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`JournalWriteGate.__has_raw_journal_redirect()`
	@staticmethod
	def __seg_has_unsafe_redir(seg: list, eff_cwd: str, depth: int) -> bool:
		r = False
		for i, t in enumerate(seg):
			if t.kind in ('op', 'redirect') and '>' in t.value:
				tgt = str(seg[i + 1].value) if i + 1 < len(seg) and seg[i + 1].kind not in ('op', 'redirect') else ''
				if not JournalWriteGate.__is_safe_non_journal_redir(str(t.value), tgt, eff_cwd):
					r = True
					break
			elif t.kind in ('scriptblock', 'subshell') and JournalWriteGate.__has_raw_journal_redirect(str(t.value), eff_cwd, depth + 1):
				r = True
				break
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.check()`
	@staticmethod
	def __shell_mutates_journal(cmd: str, cwd_raw: str) -> bool:
		exp = CommandParser.expand_local_vars(cmd) if '$' in cmd else cmd
		blob = f'{cmd} {exp} {cwd_raw}'.lower()
		# 2026-12-30
		# "Harden read-only journal and turn-state shell and Python AST inspection":
		# https://github.com/dmitry-ai/harness/issues/1407
		return ('\ua66e' in blob or '\\ua66e' in blob) and JournalWriteGate.__pipelines_mutate_journal(exp, cwd_raw)
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__text_mentions_journal()`
	@staticmethod
	def __split_candidates(decoded: str, *, split_spaces: bool=True) -> list[str]:
		cands = [decoded]
		# 2026-12-30
		# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1429
		for sep in ('"', "'", '`', ' ', '\t', '\n', '(', ')', ',', ';', '=') if split_spaces else ('"', "'", '`', '\t', '\n', '(', ')', ',', ';', '='):
			if sep in decoded:
				cands.extend(decoded.split(sep))
		extra = [c.split(':', 1)[1] for c in cands if c.startswith('-') and ':' in c]
		return cands + extra
	# 2026-12-30
	# "Harden read-only journal and turn-state shell and Python AST inspection":
	# https://github.com/dmitry-ai/harness/issues/1407
	# @used-by :meth:`JournalWriteGate.__is_safe_journal_inv()`
	@staticmethod
	def __strip_non_journal_redirects(inv, eff_cwd: str):
		redirs = tuple((getattr(inv, 'redirects', ()) or ()))
		r = inv
		if redirs and all((JournalWriteGate.__is_safe_non_journal_redir(str(op), str(tgt), eff_cwd) for op, tgt in redirs)):
			from dataclasses import replace
			r = replace(inv, redirects=())
		return r
	# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
	# @used-by :meth:`JournalWriteGate.__inv_mentions_journal()`
	# @used-by :meth:`JournalWriteGate.__path_targets_journal()`
	# @used-by :meth:`JournalWriteGate.__pipelines_mutate_journal()`
	@staticmethod
	def __text_mentions_journal(raw: str, *, split_spaces: bool=True) -> bool:
		decoded = str(raw or '').replace('\\ua66e', '\ua66e').replace('\\uA66E', '\ua66e').replace('\\u227a', '\u227a').replace('\\u227A', '\u227a').replace('\\u227b', '\u227b').replace('\\u227B', '\u227b')
		# 2026-12-30
		# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1429
		return '\ua66e' in decoded and any((JournalWriteGate.__is_journal_target(c) for c in JournalWriteGate.__split_candidates(decoded, split_spaces=split_spaces)))
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	# @used-by :meth:`JournalWriteGate.__inv_mentions_journal()`
	@staticmethod
	def __unwrap_plain_wrapper(inv) -> str | None:
		stem, args = (Path(str(getattr(inv, 'raw_executable', '') or '').replace('\\', '/')).stem.lower(), tuple((str(a) for a in (getattr(inv, 'args', ()) or ()))))
		return args[1] if stem in JournalWriteGate.__SHELL_WRAPPER_EXES and 2 == len(args) and args[0].lower() in ('-c', '-lc') and (not getattr(inv, 'has_heredoc', False)) and (not getattr(inv, 'env_overrides', ())) and (not getattr(inv, 'wrappers', ())) and (not getattr(inv, 'redirects', ())) and (not any((t.kind in ('here_string', 'heredoc', 'scriptblock', 'subshell') for t in (getattr(inv, 'tokens', ()) or ())))) else None
	# 2026-12-30
	# "Preserve quoted-space legacy paths and nested wrapper blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1429
	# @used-by :meth:`JournalWriteGate.__inv_mentions_journal()`
	@staticmethod
	def __wrapper_mentions_journal(inner: str, eff_cwd: str, depth: int) -> bool:
		sub_invs, sub_cwd = (CommandParser.parse_all(inner), eff_cwd)
		r = (not sub_invs) or JournalWriteGate.__has_raw_journal_redirect(inner, eff_cwd, depth + 1)
		for si in ([] if r else sub_invs):
			if JournalWriteGate.__inv_mentions_journal(si, sub_cwd, depth + 1):
				r = True
				break
			sub_cwd = JournalWriteGate.__advance_cwd(si, sub_cwd)
		return r