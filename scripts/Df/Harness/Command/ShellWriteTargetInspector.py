# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ParsedInvocation import ParsedInvocation
# 2026-12-31
# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
# https://github.com/dmitry-ai/harness/issues/1523
from Df.Harness.Command.PowerShellBuiltinTokenFilter import PowerShellBuiltinTokenFilter
# 2027-01-01
# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
# https://github.com/dmitry-ai/harness/issues/1641
from Df.Harness.Command.QuietPythonAst import QuietPythonAst
# 2026-12-27
# "Track virtual working directories across shell write-target analysis":
# https://github.com/dmitry-ai/harness/issues/1099
from Df.Harness.Command.ShellCwdTracker import ShellCwdTracker
from Df.Harness.Command.ShellToken import ShellToken
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from agent_tools.shell_audit import normalize_host_path
import ast
import json
# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
class ShellWriteTargetInspector:
	__MAGENTO_VALUE_FLAGS = frozenset({'--env', '--format', '--include-path', '--m2-versions-root', '--max-file-bytes', '--max-files', '--max-total-bytes', '--mode', '--path', '--store-root'})
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__embedded_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@staticmethod
	def __ast_write_paths(code: str, quote: str='') -> list[tuple[str, str, str]]:
		r: list[tuple[str, str, str]] = []
		# 2027-01-01
		# "Suppress SyntaxWarning in shell-fragment Python AST parsing via QuietPythonAst":
		# https://github.com/dmitry-ai/harness/issues/1641
		tree = QuietPythonAst.parse(code)
		if None is not tree:
			pvars: dict[str, str] = {}
			for node in ast.walk(tree):
				if isinstance(node, ast.Assign) and 1 == len(node.targets) and isinstance(node.targets[0], ast.Name) and None is not (pv := ShellWriteTargetInspector.__path_lit(node.value)):
					pvars[node.targets[0].id] = pv
				elif isinstance(node, ast.Call) and None is not (tgt := ShellWriteTargetInspector.__call_write_target(node, pvars)):
					r.append((tgt, quote, 'word'))
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__ast_write_paths()`
	@staticmethod
	def __call_write_target(node: ast.Call, pvars: dict[str, str]) -> str | None:
		fn, r = (node.func, None)
		if isinstance(fn, ast.Name) and 'open' == fn.id and ShellWriteTargetInspector.__open_is_write(node) and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
			r = node.args[0].value
		elif isinstance(fn, ast.Attribute) and fn.attr in ('write_bytes', 'write_text'):
			r = pvars.get(fn.value.id) if isinstance(fn.value, ast.Name) else ShellWriteTargetInspector.__path_lit(fn.value)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__shell_tool_targets()`
	@classmethod
	def __copy_move_targets(cls, exe: str, toks: tuple[ShellToken, ...]) -> list[tuple[str, str, str]]:
		# 2026-12-31
		# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
		# https://github.com/dmitry-ai/harness/issues/1523
		if exe in PowerShellBuiltinTokenFilter.PS_COPY_EXES:
			r = PowerShellBuiltinTokenFilter.ps_copy_move_targets(exe, toks)
		elif None is not (dest := cls.__gnu_flag_value(toks, frozenset({'-t', '--target-directory'}))):
			r = [(dest.value, dest.quote, dest.kind)]
		else:
			pos = [t for t in toks if 'subshell' == t.kind or ('word' == t.kind and t.value and (not t.value.startswith('-')))]
			r = [(pos[-1].value, pos[-1].quote, pos[-1].kind)] if 2 <= len(pos) else []
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellWriteTargetInspector.concrete_targets_for_invocation()`
	# @used-by :meth:`ShellWriteTargetInspector.concrete_write_targets()`
	@staticmethod
	def __dedup_paths(paths: list[Path], classifications: tuple[str, ...] | None=None) -> list[Path]:
		seen, allowed, r = (set(), set(classifications) if None is not classifications else None, [])
		for full in paths:
			if (None is allowed or CodeClassifier(full).classify() in allowed) and (k := full.as_posix().lower()) not in seen:
				seen.add(k)
				r.append(full)
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellWriteTargetInspector.__scan_command_targets()`
	@classmethod
	def __dotnet_writeall_raws(cls, inv: ParsedInvocation) -> list[str]:
		out: list[str] = []
		for idx, tok in enumerate(inv.tokens):
			if '[system.io.file]::writeall' in tok.value.lower():
				nxt = inv.tokens[idx + 1] if idx + 1 < len(inv.tokens) else None
				out.extend((s for raw, _, _ in cls.__writeall_token_targets(tok, nxt) if (s := str(raw or '').strip())))
		return out
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def __embedded_targets(cls, inv: ParsedInvocation) -> list[tuple[str, str, str]]:
		out: list[tuple[str, str, str]] = []
		for idx, tok in enumerate(inv.tokens):
			if tok.kind in ('here_string', 'heredoc'):
				out.extend(cls.__ast_write_paths(tok.value, tok.quote))
			elif '[system.io.file]::writeall' in tok.value.lower():
				out.extend(cls.__writeall_token_targets(tok, inv.tokens[idx + 1] if idx + 1 < len(inv.tokens) else None))
		return out
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__partition_inv()`
	@classmethod
	def __extract_inv_targets(cls, inv: ParsedInvocation) -> list[tuple[str, str, str]]:
		r = [(tgt, quote, kind) for op, tgt, quote, kind in CommandParser.redirect_targets_with_meta(inv) if '>' in op and op not in ('1>&2', '2>&1') and tgt]
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		exe, arg_toks = (ShellCwdTracker.norm_exe(inv.raw_executable), inv.tokens[1:])
		# 2026-12-31
		# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
		# https://github.com/dmitry-ai/harness/issues/1523
		if exe in PowerShellBuiltinTokenFilter.PS_WRITE_EXES:
			r.extend(PowerShellBuiltinTokenFilter.ps_cmdlet_targets(exe, arg_toks))
		elif inv.is_python and 'inline_code' == inv.python_target_kind:
			r.extend(cls.__ast_write_paths(inv.python_target, cls.__inline_code_quote(inv)))
		elif exe in ('copy-item', 'cp', 'move-item', 'mv', 'sed', 'tee'):
			r.extend(cls.__shell_tool_targets(exe, arg_toks))
		r.extend(cls.__embedded_targets(inv))
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__copy_move_targets()`
	@staticmethod
	def __gnu_flag_value(toks: tuple[ShellToken, ...], flags: frozenset[str]) -> ShellToken | None:
		r: ShellToken | None = None
		for i, t in enumerate(toks):
			low = t.value.lower() if 'word' == t.kind else ''
			if low in flags and i + 1 < len(toks):
				r = toks[i + 1]
				break
			if (hit := next((fl for fl in flags if low.startswith(fl + '=')), '')):
				# 2026-12-27
				# "Track virtual working directories across shell write-target analysis":
				# https://github.com/dmitry-ai/harness/issues/1099
				vq = ShellCwdTracker.attached_quote(t.raw[len(hit) + 1:], t.quote)
				r = ShellToken(raw=t.raw, value=t.value[len(hit) + 1:], kind=t.kind, quote=vq, span=t.span)
				break
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@staticmethod
	def __inline_code_quote(inv: ParsedInvocation) -> str:
		return next((inv.tokens[i + 1].quote for i, t in enumerate(inv.tokens[:-1]) if 'word' == t.kind and '-c' == t.value), '')
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__call_write_target()`
	@staticmethod
	def __open_is_write(node: ast.Call) -> bool:
		mode = node.args[1].value if 2 <= len(node.args) and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str) else next((kw.value.value for kw in node.keywords if 'mode' == kw.arg and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)), '')
		return bool(mode) and any((ch in mode for ch in ('+', 'a', 'w', 'x')))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__scan_command_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.concrete_targets_for_invocation()`
	# @used-by :meth:`ShellWriteTargetInspector.unresolved_targets_for_invocation()`
	@classmethod
	def __partition_inv(cls, inv: ParsedInvocation) -> tuple[list[str], list[str]]:
		concrete, unresolved = ([], [])
		for raw, quote, kind in cls.__extract_inv_targets(inv):
			txt = str(raw or '').strip()
			# 2026-12-31
			# "Filter PowerShell builtin tokens in ShellWriteTargetInspector":
			# https://github.com/dmitry-ai/harness/issues/1523
			if PowerShellBuiltinTokenFilter.is_null_sink(txt, quote, kind):
				continue
			# 2026-12-27
			# "Track virtual working directories across shell write-target analysis":
			# https://github.com/dmitry-ai/harness/issues/1099
			is_u = 'scriptblock' == kind or ShellCwdTracker.is_unresolved_token(txt, quote, kind)
			tok_out = f'{{{txt}}}' if is_u and 'scriptblock' == kind and (not txt.startswith('{')) else (f'({txt})' if is_u and 'subshell' == kind and (not txt.startswith(('(', '$('))) else txt)
			(unresolved if is_u else concrete).append(tok_out)
		return (concrete, unresolved)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__ast_write_paths()`
	# @used-by :meth:`ShellWriteTargetInspector.__call_write_target()`
	@staticmethod
	def __path_lit(node: ast.AST) -> str | None:
		name = (node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else '')) if isinstance(node, ast.Call) else ''
		return node.args[0].value if name in ('Path', 'PosixPath', 'PurePath', 'PurePosixPath', 'PureWindowsPath', 'WindowsPath') and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str) else None
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellWriteTargetInspector.__scan_command_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.has_unresolved_magento_pull_snapshot()`
	# @used-by :meth:`ShellWriteTargetInspector.unresolved_targets_for_invocation()`
	@classmethod
	def __pull_snapshot_unresolved(cls, inv: ParsedInvocation, trk: ShellCwdTracker) -> list[str]:
		p = cls.__pull_snapshot_tokens(inv)
		if None is p or p[2]:
			r: list[str] = []
		else:
			r = [trk.qualify_unresolved(f'({t.value})' if 'subshell' == t.kind and (not t.value.startswith(('(', '$('))) else t.value) for t in (p[0], p[1]) if None is not t and ShellCwdTracker.is_unresolved_token(t.value, t.quote, t.kind)]
			if (not r) and None is not (tainted := cls.__pull_tainted_token(p, trk)):
				r = [tainted]
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellWriteTargetInspector.__pull_snapshot_unresolved()`
	@staticmethod
	def __pull_tainted_token(p: tuple[ShellToken | None, ShellToken | None, bool], trk: ShellCwdTracker) -> str | None:
		eff = p[1] if None is not p[1] else p[0]
		return ShellCwdTracker.qualify_tainted(eff.value if None is not eff else '.') if (trk.is_tainted if None is eff else trk.is_unresolvable(eff.value)) else None
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__pull_snapshot_unresolved()`
	# @used-by :meth:`ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	@classmethod
	def __pull_snapshot_tokens(cls, inv: ParsedInvocation) -> tuple[ShellToken | None, ShellToken | None, bool] | None:
		hit = CommandParser.classify_invocation(inv)
		r: tuple[ShellToken | None, ShellToken | None, bool] | None = None
		if None is not hit and hit[0] in ('harness', 'upwork_project') and 'magento-sync' == hit[1]:
			idx = next((i + 1 for i, t in enumerate(inv.tokens) if 'word' == t.kind and 'magento-sync' == t.value.lower()), len(inv.tokens))
			r = cls.__scan_magento_sync_tail(inv.tokens[idx:])
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.magento_pull_snapshot_targets()`
	@staticmethod
	def __resolve_magento_store(proj_raw: str, store_raw: str, trk: ShellCwdTracker) -> Path | None:
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		if store_raw:
			r: Path | None = trk.resolve_target(store_raw)
		elif proj_raw:
			proj = trk.resolve_target(proj_raw)
			r = ShellWriteTargetInspector.resolve_project_store(proj) if None is not proj else None
		else:
			r = None
		return r
	# 2026-12-27
	# "Track virtual working directories across shell write-target analysis":
	# https://github.com/dmitry-ai/harness/issues/1099
	# @used-by :meth:`ShellWriteTargetInspector.concrete_write_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.unresolved_dynamic_write_targets()`
	@classmethod
	def __scan_command_targets(cls, cmd: str, cwd: Path | None, *, include_pull: bool=True) -> tuple[list[Path], list[str]]:
		concrete, unresolved = ([], [])
		if isinstance(cmd, str) and cmd.strip():
			for inv, trk in ShellCwdTracker.iter_command_invocations(cmd, CommandParser.parse_all(cmd), cwd):
				c_raws, u_raws = cls.__partition_inv(inv)
				c_paths, u_out = trk.partition_resolved(c_raws, u_raws, cls.__dotnet_writeall_raws(inv))
				concrete.extend(c_paths)
				unresolved.extend(u_out)
				if include_pull:
					unresolved.extend(cls.__pull_snapshot_unresolved(inv, trk))
		return (concrete, unresolved)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__pull_snapshot_tokens()`
	@classmethod
	def __scan_magento_sync_tail(cls, tail: tuple[ShellToken, ...]) -> tuple[ShellToken | None, ShellToken | None, bool] | None:
		st: dict[str, object] = {'dry': False, 'pos': [], 'store': None}
		i = 0
		while i < len(tail):
			i = cls.__step_magento_tok(tail, i, st)
		pos = st['pos'] if isinstance(st['pos'], list) else []
		return (pos[1] if 2 <= len(pos) else None, st['store'] if isinstance(st['store'], ShellToken) else None, bool(st['dry'])) if pos and 'word' == pos[0].kind and 'pull-snapshot' == pos[0].value.lower() else None
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__extract_inv_targets()`
	@classmethod
	def __shell_tool_targets(cls, exe: str, toks: tuple[ShellToken, ...]) -> list[tuple[str, str, str]]:
		if 'tee' == exe:
			r = [(t.value, t.quote, t.kind) for t in toks if 'subshell' == t.kind or ('word' == t.kind and t.value and (not t.value.startswith('-')))]
		elif 'sed' == exe:
			in_place = any(('word' == t.kind and (t.value.startswith('-i') or '--in-place' == t.value) for t in toks))
			pos = [t for t in toks if 'subshell' == t.kind or ('word' == t.kind and t.value and (not t.value.startswith('-')))]
			r = [(pos[-1].value, pos[-1].quote, pos[-1].kind)] if pos and in_place else []
		else:
			r = cls.__copy_move_targets(exe, toks)
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__scan_magento_sync_tail()`
	@classmethod
	def __step_magento_tok(cls, tail: tuple[ShellToken, ...], i: int, st: dict[str, object]) -> int:
		tok, low, nxt = (tail[i], tail[i].value.lower() if 'word' == tail[i].kind else '', i + 1)
		if '--dry-run' == low:
			st['dry'] = True
		elif '--store-root' == low and nxt < len(tail):
			st['store'], nxt = (tail[nxt], i + 2)
		elif low.startswith('--store-root='):
			# 2026-12-27
			# "Track virtual working directories across shell write-target analysis":
			# https://github.com/dmitry-ai/harness/issues/1099
			st['store'] = ShellToken(raw=tok.raw, value=tok.value.split('=', 1)[1], kind=tok.kind, quote=ShellCwdTracker.attached_quote(tok.raw.split('=', 1)[1], tok.quote), span=tok.span)
		elif low in cls.__MAGENTO_VALUE_FLAGS and nxt < len(tail):
			nxt = i + 2
		elif 'subshell' == tok.kind or ('word' == tok.kind and (not tok.value.startswith('-'))):
			if isinstance(st['pos'], list):
				st['pos'].append(tok)
		return nxt
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.resolve_project_store()`
	# @used-by tests/201–220/218.py::T218::t6
	@staticmethod
	def __store_from_env_json(proj: Path) -> Path | None:
		# 2027-01-02
		# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
		# https://github.com/dmitry-ai/harness/issues/1712
		env_f = next((p for p in (proj / 'ꘖ/Ⰿ/♕/environments.json', proj / 'ꘖ/environments.json', proj / '_/ꘖ/environments.json') if p.is_file()), None)
		r: Path | None = None
		if None is not env_f:
			try:
				doc = json.loads(env_f.read_text(encoding='utf-8-sig'))
				raw = str(((doc.get('environments') or {}).get('local') or {}).get('root_dir') or '').strip()
				r = normalize_host_path(raw).resolve() if raw and '${' not in raw else None
			except (AttributeError, OSError, ValueError):
				r = None
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.resolve_project_store()`
	@staticmethod
	def __store_from_paths_json(proj: Path) -> Path | None:
		try:
			from agent_tools.path_registry import project_paths
			pp = project_paths(proj)
			raw = str(pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or '').strip()
			r: Path | None = normalize_host_path(raw).resolve() if raw and '${' not in raw else None
		except (FileNotFoundError, OSError, ValueError):
			r = None
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ShellWriteTargetInspector.__dotnet_writeall_raws()`
	# @used-by :meth:`ShellWriteTargetInspector.__embedded_targets()`
	@staticmethod
	def __writeall_token_targets(tok: ShellToken, nxt: ShellToken | None) -> list[tuple[str, str, str]]:
		r: list[tuple[str, str, str]] = []
		if -1 != (lp := tok.value.find('(')):
			after = tok.value[lp + 1:].strip()
			if not after and None is not nxt:
				r = [(nxt.value.rstrip(',)'), nxt.quote, nxt.kind)]
			elif after.startswith(('(', '$(')):
				r = [(after.split(',', 1)[0].strip(), '', 'subshell')]
			elif after:
				raw_lp = tok.raw.find('(')
				q = 'single' if -1 != raw_lp and tok.raw[raw_lp + 1:].lstrip().startswith("'") else ''
				r = [(after.split(',', 1)[0].rstrip(')').strip(), q, 'word')]
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__collect_shell_targets()`
	# @used-by tests/101–120/105.py::T105::t14
	@classmethod
	def concrete_targets_for_invocation(cls, inv: ParsedInvocation, *, cwd: Path | None=None) -> list[Path]:
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		return cls.__dedup_paths(ShellCwdTracker(cwd).partition_resolved(cls.__partition_inv(inv)[0], ())[0])
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Arch.ReviewerCallFilter.ReviewerCallFilter.is_unsafe_reviewer_command()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__allows_shell()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__scan_shell_targets()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__check_shell_readonly()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__collect_pending_targets()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__extract_shell_parts()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.concrete_write_targets()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.shell_write_targets()`
	# @used-by tests/101–120/105.py
	# @used-by tests/101–120/105.py::T105::t1
	# @used-by tests/101–120/105.py::T105::t10
	# @used-by tests/101–120/105.py::T105::t15
	# @used-by tests/101–120/105.py::T105::t2
	# @used-by tests/101–120/105.py::T105::t3
	# @used-by tests/101–120/105.py::T105::t7
	# @used-by tests/101–120/107.py
	# @used-by tests/101–120/107.py::T107::t1
	# @used-by tests/101–120/107.py::T107::t10
	# @used-by tests/101–120/107.py::T107::t11
	# @used-by tests/101–120/107.py::T107::t12
	# @used-by tests/101–120/107.py::T107::t2
	# @used-by tests/101–120/107.py::T107::t3
	# @used-by tests/101–120/107.py::T107::t4
	# @used-by tests/101–120/107.py::T107::t5
	# @used-by tests/101–120/107.py::T107::t6
	# @used-by tests/101–120/107.py::T107::t7
	# @used-by tests/101–120/107.py::T107::t9
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	# @used-by tests/201–220/218.py::T218::t2
	# @used-by tests/201–220/218.py::T218::t3
	# @used-by tests/201–220/218.py::T218::t4
	# @used-by tests/201–220/218.py::T218::t5
	# @used-by tests/241–260/248.py::T248::t2
	# @used-by tests/61–80/62.py::T62::t11
	# @used-by tests/61–80/62.py::T62::t12
	# @used-by tests/61–80/62.py::T62::t14
	# @used-by tests/61–80/62.py::T62::t16
	# @used-by tests/61–80/62.py::T62::t17
	# @used-by tests/61–80/62.py::T62::t20
	# @used-by tests/61–80/62.py::T62::t21
	# @used-by tests/61–80/68.py
	@classmethod
	def concrete_write_targets(cls, cmd: str, *, cwd: Path | None=None, classifications: tuple[str, ...] | None=None) -> list[Path]:
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		concrete, _ = cls.__scan_command_targets(cmd, cwd, include_pull=False)
		return cls.__dedup_paths(concrete, classifications) if concrete else []
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__evaluate_shell()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_governed_dynamic_target()`
	# @used-by tests/101–120/105.py::T105::t10
	# @used-by tests/101–120/105.py::T105::t4
	@staticmethod
	def dynamic_probe_path(raw_tok: str, *, cwd: Path | None=None) -> Path | None:
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		return ShellCwdTracker.probe_dynamic_path(raw_tok, cwd)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Arch.ReviewerCallFilter.ReviewerCallFilter.is_unsafe_reviewer_command()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.has_unresolved_dynamic_write()`
	# @used-by tests/101–120/105.py::T105::t1
	# @used-by tests/101–120/105.py::T105::t2
	# @used-by tests/101–120/105.py::T105::t3
	# @used-by tests/101–120/107.py::T107::t1
	# @used-by tests/101–120/107.py::T107::t10
	# @used-by tests/101–120/107.py::T107::t11
	# @used-by tests/101–120/107.py::T107::t12
	# @used-by tests/101–120/107.py::T107::t2
	# @used-by tests/101–120/107.py::T107::t3
	# @used-by tests/101–120/107.py::T107::t4
	# @used-by tests/101–120/107.py::T107::t5
	# @used-by tests/101–120/107.py::T107::t6
	# @used-by tests/101–120/107.py::T107::t7
	# @used-by tests/101–120/107.py::T107::t9
	# @used-by tests/201–220/218.py::T218::t3
	# @used-by tests/201–220/218.py::T218::t4
	# @used-by tests/201–220/218.py::T218::t5
	# @used-by tests/61–80/62.py::T62::t11
	# @used-by tests/61–80/62.py::T62::t12
	# @used-by tests/61–80/62.py::T62::t14
	# @used-by tests/61–80/62.py::T62::t15
	# @used-by tests/61–80/62.py::T62::t16
	# @used-by tests/61–80/62.py::T62::t20
	# @used-by tests/61–80/62.py::T62::t21
	@classmethod
	def has_unresolved_dynamic_write(cls, cmd: str, *, cwd: Path | None=None) -> bool:
		return bool(cls.unresolved_dynamic_write_targets(cmd, cwd=cwd))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__unresolved_dynamic_write_error()`
	# @used-by tests/101–120/105.py::T105::t10
	# @used-by tests/101–120/105.py::T105::t4
	# @used-by tests/61–80/62.py::T62::t20
	@classmethod
	def has_unresolved_magento_pull_snapshot(cls, cmd: str, *, cwd: Path | None=None) -> bool:
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		return isinstance(cmd, str) and 'pull-snapshot' in cmd.lower() and any((bool(cls.__pull_snapshot_unresolved(inv, trk)) for inv, trk in ShellCwdTracker.iter_command_invocations(cmd, CommandParser.parse_all(cmd), cwd)))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__collect_extra_run_targets()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__extract_shell_parts()`
	# @used-by tests/101–120/105.py::T105::t4
	# @used-by tests/61–80/62.py::T62::t14
	# @used-by tests/61–80/62.py::T62::t18
	# @used-by tests/61–80/62.py::T62::t20
	@classmethod
	def magento_pull_snapshot_targets(cls, cmd: str, *, cwd: Path | None=None) -> list[Path]:
		r: list[Path] = []
		if isinstance(cmd, str) and 'pull-snapshot' in cmd.lower():
			stores: dict[str, Path] = {}
			# 2026-12-27
			# "Track virtual working directories across shell write-target analysis":
			# https://github.com/dmitry-ai/harness/issues/1099
			for inv, trk in ShellCwdTracker.iter_command_invocations(cmd, CommandParser.parse_all(cmd), cwd):
				if None is not (p := cls.__pull_snapshot_tokens(inv)) and (not p[2]) and (None is p[1] or (not ShellCwdTracker.is_unresolved_token(p[1].value, p[1].quote, p[1].kind))):
					p_raw = '' if None is p[0] or ShellCwdTracker.is_unresolved_token(p[0].value, p[0].quote, p[0].kind) else p[0].value
					if None is not (store := cls.__resolve_magento_store(p_raw, '' if None is p[1] else p[1].value, trk)):
						stores.setdefault(store.as_posix().lower(), store)
			r = list(stores.values())
		return r
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__discover_repos()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__has_governed_project_repo()`
	# @used-by :meth:`ShellWriteTargetInspector.__resolve_magento_store()`
	# @used-by tests/61–80/62.py::T62::t14
	@classmethod
	def resolve_project_store(cls, proj: Path) -> Path | None:
		return cls.__store_from_env_json(proj) or cls.__store_from_paths_json(proj)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__allows_shell()`
	# @used-by :meth:`Df.Harness.Gate.AnalyticalToolCallSpecification.AnalyticalToolCallSpecification.__scan_shell_targets()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__check_shell_readonly()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__can_skip_without_transcript()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__unresolved_dynamic_write_error()`
	# @used-by :meth:`Df.Harness.Tdd.CommandInspector.CommandInspector.unresolved_dynamic_write_targets()`
	# @used-by :meth:`ShellWriteTargetInspector.has_unresolved_dynamic_write()`
	# @used-by tests/101–120/105.py::T105::t10
	# @used-by tests/101–120/105.py::T105::t4
	# @used-by tests/201–220/218.py::T218::t2
	# @used-by tests/201–220/218.py::T218::t4
	# @used-by tests/201–220/218.py::T218::t5
	@classmethod
	def unresolved_dynamic_write_targets(cls, cmd: str, *, cwd: Path | None=None) -> list[str]:
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		_, unresolved = cls.__scan_command_targets(cmd, cwd)
		return list(dict.fromkeys(unresolved))
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__collect_shell_targets()`
	# @used-by tests/101–120/105.py::T105::t14
	# @used-by tests/201–220/218.py::T218::t3
	@classmethod
	def unresolved_targets_for_invocation(cls, inv: ParsedInvocation) -> list[str]:
		# 2026-12-27
		# "Track virtual working directories across shell write-target analysis":
		# https://github.com/dmitry-ai/harness/issues/1099
		trk = ShellCwdTracker()
		return list(dict.fromkeys([*trk.partition_resolved(*cls.__partition_inv(inv))[1], *cls.__pull_snapshot_unresolved(inv, trk)]))