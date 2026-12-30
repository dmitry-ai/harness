# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
import os
# 2026-12-30
# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
# https://github.com/dmitry-ai/harness/issues/1304
class FreestyleReadOnlyGuard:
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	FAST_PATH_MODES = frozenset({'analytical', 'intrinsic_freestyle', 'releasing_reviewer', 'user_freestyle'})
	MUTATING_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	PATH_KEYS = ('AbsolutePath', 'Cwd', 'DirectoryPath', 'Path', 'SearchPath', 'TargetFile', 'filePath', 'file_path', 'path', 'workdir')
	READ_TOOLS = frozenset({'find_by_name', 'glob', 'grep', 'grep_search', 'list_dir', 'read', 'read_file', 'view_file'})
	REVIEWER_ISOLATION_TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec', 'exec_command', 'multi_replace_file_content', 'patch', 'read', 'read_file', 'replace_file_content', 'run_command', 'shell', 'view_file', 'write', 'write_file', 'write_to_file'})
	SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
	__HARNESS_CORE_ROOT = Path(__file__).resolve().parents[4]
	__PY_MUTATE_FUNCS = frozenset({'chmod', 'chown', 'copy', 'copy2', 'copyfile', 'copytree', 'hardlink_to', 'link', 'makedirs', 'mkdir', 'move', 'remove', 'rename', 'replace', 'rmdir', 'rmtree', 'symlink', 'symlink_to', 'touch', 'truncate', 'unlink', 'write_bytes', 'write_text'})
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__call_writes_non_temp()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__open_writes_non_temp()`
	@classmethod
	def __arg_is_temp(cls, expr: ast.AST | None, pvars: dict[str, tuple[bool, str | None]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		cwd_p, proj, allow_temp = ctx
		is_tmp, lit = cls.__eval_path_expr(expr, pvars) if allow_temp else (False, None)
		cand = None if None is lit else (Path(lit) if Path(lit).is_absolute() else ((cwd_p / lit) if None is not cwd_p else None))
		return allow_temp and (is_tmp or (None is not cand and cls.is_system_temp_path(cand, proj)))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__scan_py_node()`
	@classmethod
	def __bind_py_node(cls, node: Any, state: tuple[dict[str, tuple[bool, str | None]], set[str], set[str]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		import ast
		val = getattr(node, 'context_expr', getattr(node, 'value', None))
		tgt = getattr(node, 'optional_vars', getattr(node, 'target', node.targets[0] if 1 == len(getattr(node, 'targets', ())) else None))
		r = cls.__scan_py_node(val, state, ctx)
		if (not r) and isinstance(tgt, ast.Name) and None is not val:
			state[0][tgt.id] = cls.__eval_path_expr(val, state[0])
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__scan_py_node()`
	@classmethod
	def __call_writes_non_temp(cls, node: Any, state: tuple[dict[str, tuple[bool, str | None]], set[str], set[str]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		import ast
		fn = node.func
		fname = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else '')
		return cls.__open_writes_non_temp(node, state[0], ctx) if 'open' == fname or (isinstance(fn, ast.Name) and fn.id in state[2]) else (bool(fname in cls.__PY_MUTATE_FUNCS and (isinstance(fn, ast.Attribute) or fname in state[1])) and ((not (tgts := cls.__mut_targets(node, fname))) or any((not cls.__arg_is_temp(t, state[0], ctx) for t in tgts))))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__inv_mutates_non_temp()`
	@classmethod
	def __check_py_ast(cls, code: str, ctx: tuple[Path | None, Path | None, bool]) -> bool:
		import ast
		try:
			r = cls.__scan_py_node(ast.parse(code), ({}, set(), set()), ctx)
		except SyntaxError:
			r = any((tok in code.lower() for tok in ('.open(', '.unlink(', '.write_bytes(', '.write_text(', 'open(', 'rmtree(')))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.check_intrinsic()`
	# @used-by :meth:`FreestyleReadOnlyGuard.check_releasing_reviewer_strict()`
	# @used-by :meth:`FreestyleReadOnlyGuard.fast_path_decision()`
	@classmethod
	def __check_readonly(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None, *, releasing: bool=False) -> str | None:
		safe, (canon, _, _) = (args if isinstance(args, Mapping) else {}, cls.__extract_workspace(payload))
		cwd_p = Path(cwd_r).resolve() if (cwd_r := (str(payload.get('cwd') or '').strip() if isinstance(payload, Mapping) else '')) else canon
		return f'Read-only agent cannot modify files via {name}' if name in cls.MUTATING_TOOLS else (cls.__check_shell_readonly(str(safe.get('CommandLine') or safe.get('command') or safe.get('cmd') or ''), cwd_p, canon or cwd_p, releasing=releasing) if name in cls.SHELL_TOOLS else (cls.__check_sibling_read(safe, canon or cwd_p, include_active_packages=releasing) if name in cls.READ_TOOLS else None))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__check_readonly()`
	@classmethod
	def __check_shell_readonly(cls, cmd: str, cwd_p: Path | None, proj: Path | None, *, releasing: bool=False) -> str | None:
		r: str | None = None
		if cmd.strip():
			from Df.Harness.Command.CommandParser import CommandParser
			from Df.Harness.Command.ShellWriteTargetInspector import ShellCwdTracker, ShellWriteTargetInspector
			r = 'Shell write target outside allowed read-only scope blocked' if cls.__shell_targets_blocked(cmd, ShellWriteTargetInspector.concrete_write_targets(cmd, cwd=cwd_p), ShellWriteTargetInspector.unresolved_dynamic_write_targets(cmd, cwd=cwd_p), (proj, releasing)) else ('Mutating git, shell, or inline Python command outside allowed read-only scope blocked' if any((cls.__is_mutating_git_inv(inv) or cls.__inv_mutates_non_temp(inv, cmd, (trk, proj, not releasing)) for inv, trk in ShellCwdTracker.iter_command_invocations(cmd, CommandParser.parse_all(cmd), cwd=cwd_p))) else None)
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__check_readonly()`
	@classmethod
	def __check_sibling_read(cls, args: Mapping[str, Any], proj: Path | None, *, include_active_packages: bool=False) -> str | None:
		r: str | None = None
		# 2026-12-30
		# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
		# https://github.com/dmitry-ai/harness/issues/1405
		if None is not proj:
			from agent_tools.project_rename_state import daily_root_for, find_sibling_project_path_scoped
			if None is not (daily := daily_root_for(proj)):
				extra = [cls.__HARNESS_CORE_ROOT]
				if include_active_packages:
					from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
					from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
					from Df.Harness.lib.trace_review import _validated_target_roots
					extra.extend((p for c in (proj, proj / '_') if ReviewIndexRepository.index_path(c).is_file() for e in (ReviewIndexRepository.load(c).get('packages') or {}).values() if isinstance(e, Mapping) and e.get('state') in (ReviewPackageState.DISPATCHED, ReviewPackageState.FROZEN) and (raw := str(e.get('target_repo') or '').strip()) for p in _validated_target_roots(raw, proj, daily)))
				sib = next((h for k in cls.PATH_KEYS if isinstance((v := args.get(k)), str) and v.strip() and None is not (h := find_sibling_project_path_scoped(v, (proj, daily), extra_allowed_roots=tuple(dict.fromkeys(extra)), allow_journal_reads=not include_active_packages))), None)
				r = f'Cross-project read outside analysis scope blocked ({sib})' if None is not sib else None
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.classify_payload()`
	@staticmethod
	def __classify_store_mode(tdir: Path | None, cid: str, ptr: Mapping[str, Any] | None=None) -> str:
		r = 'strict'
		if None is not tdir and cid:
			from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
			from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			owner, intrinsic, blocked = ActivePolicyProjection.resolve_freestyle_owner(tdir, cid, first_ptr=ptr)
			# 2026-12-30
			# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
			# https://github.com/dmitry-ai/harness/issues/1351
			eff = ActivePolicyProjection.resolve_handoff_turns_dir(tdir, owner) if owner and (not blocked) and (owner != cid or not isinstance(ptr, Mapping) or bool(str(ptr.get('handoff_target_root') or '').strip())) else tdir
			no_em = (not blocked) and bool(owner) and None is EmergencyOverrideStore.load_active(tdir, owner) and (eff == tdir or None is EmergencyOverrideStore.load_active(eff, owner))
			r = 'intrinsic_freestyle' if intrinsic else ('user_freestyle' if no_em and (None is not FreestyleOverrideStore.load_active(tdir, owner) or (eff != tdir and None is not FreestyleOverrideStore.load_active(eff, owner))) else ('analytical' if no_em and ActivePolicyProjection.resolve_analytical_owner(tdir, cid, first_ptr=ptr) else 'strict'))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.classify_payload()`
	@classmethod
	def __collect_role_tags(cls, payload: Mapping[str, Any], ptr: Mapping[str, Any] | None, cid: str, known: frozenset[str]) -> set[str]:
		tags = {str(v).strip().lower() for m in (ptr or {}, payload) for k in ('agent', 'agent_name', 'role') if (v := m.get(k))}
		if cid and (not (tags & known)) and 'primary' != str((ptr or {}).get('role') or '').strip().lower():
			tags.add(cls.__db_child_agent(payload, ptr, cid))
		return tags
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__collect_role_tags()`
	@classmethod
	def __db_child_agent(cls, payload: Mapping[str, Any], ptr: Mapping[str, Any] | None, cid: str) -> str:
		src = ptr if isinstance(ptr, Mapping) else {}
		db_raw = str(src.get('db_path') or payload.get('dbPath') or payload.get('db_path') or '').strip()
		be_raw, tr_raw = (str(src.get('backend') or '').strip(), str(payload.get('transcriptPath') or payload.get('transcript_path') or '').strip())
		be_dir = Path(be_raw) if be_raw else (next((a for a in Path(tr_raw).resolve().parents[:6] if (a / 'conversation_summaries.db').is_file()), None) if tr_raw else None)
		return cls.__query_db_agent(Path(db_raw), 'SELECT parent_id, agent FROM session_v2 WHERE LOWER(id)=LOWER(?)', cid) if db_raw else (cls.__query_db_agent(be_dir / 'conversation_summaries.db', 'SELECT parent_conversation_id, agent_name FROM conversation_summaries WHERE lower(conversation_id)=?', cid.lower()) if None is not be_dir else '')
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__eval_path_expr()`
	@classmethod
	def __eval_path_call(cls, expr: ast.Call, pvars: dict[str, tuple[bool, str | None]]) -> tuple[bool, str | None]:
		fn = getattr(expr.func, 'id', '') or getattr(expr.func, 'attr', '')
		return (True, None) if fn in ('NamedTemporaryFile', 'SpooledTemporaryFile', 'TemporaryDirectory', 'TemporaryFile', 'gettempdir', 'mkdtemp', 'mkstemp') else (cls.__eval_path_expr(expr.args[0], pvars) if fn in ('Path', 'PosixPath', 'WindowsPath') and expr.args else ((True, None) if 'join' == fn and 2 <= len(expr.args) and cls.__eval_path_expr(expr.args[0], pvars)[0] and all((cls.__is_safe_rel_part(cls.__eval_path_expr(a, pvars)[1]) for a in expr.args[1:])) else (False, None)))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__arg_is_temp()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__bind_py_node()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__eval_path_call()`
	@classmethod
	def __eval_path_expr(cls, expr: Any, pvars: dict[str, tuple[bool, str | None]]) -> tuple[bool, str | None]:
		import ast
		if not (isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Div)):
			r: tuple[bool, str | None] = (False, expr.value) if isinstance(expr, ast.Constant) and isinstance(expr.value, str) else (pvars.get(expr.id, (False, None)) if isinstance(expr, ast.Name) else (cls.__eval_path_call(expr, pvars) if isinstance(expr, ast.Call) else (False, None)))
		else:
			(lt, ll), (_, rl) = (cls.__eval_path_expr(expr.left, pvars), cls.__eval_path_expr(expr.right, pvars))
			r = (True, None) if lt and cls.__is_safe_rel_part(rl) else ((False, f'{ll}/{rl}') if (not lt) and None is not ll and None is not rl else (False, None))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__inv_mutates_non_temp()`
	# @used-by :meth:`FreestyleReadOnlyGuard.check_agent_freestyle_enable()`
	@staticmethod
	def __extract_heredocs(cmd: str) -> list[str]:
		lns, out, i = (cmd.replace('\r\n', '\n').splitlines(), [], 0)
		while i < len(lns):
			tail = lns[i].split('<<', 1)[1].lstrip('-').strip() if '<<' in lns[i] else ''
			if (tok := (tail.split(None, 1)[0].strip('\'"') if tail else '')) and tok.replace('_', '').isalnum():
				end = next((j for j in range(i + 1, len(lns)) if lns[j].strip() == tok), len(lns))
				out.append('\n'.join(lns[i + 1:end]))
				i = end
			i += 1
		return out
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__check_readonly()`
	# @used-by :meth:`FreestyleReadOnlyGuard.classify_payload()`
	@staticmethod
	def __extract_workspace(payload: Mapping[str, Any] | None) -> tuple[Path | None, Path | None, str]:
		# 2026-12-30
		# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
		# https://github.com/dmitry-ai/harness/issues/1351
		from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
		return AnalyticalToolCallSpecification.extract_payload_workspace(payload)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__check_shell_readonly()`
	@classmethod
	def __inv_mutates_non_temp(cls, inv: Any, cmd: str, ctx: tuple[Any, Path | None, bool]) -> bool:
		trk, proj, allow_temp = ctx
		exe = str(getattr(inv, 'executable', '') or '').strip().lower()
		if inv.is_python and ('inline_code' == inv.python_target_kind or getattr(inv, 'has_heredoc', False)):
			bodies = [str(inv.python_target or '')] if 'inline_code' == inv.python_target_kind else cls.__extract_heredocs(cmd)
			r = (not bodies) or any((cls.__check_py_ast(b, (trk.resolve_target('.'), proj, allow_temp)) for b in bodies))
		elif exe in ('chmod', 'chown', 'clear-content', 'del', 'erase', 'mkdir', 'new-item', 'ni', 'rd', 'remove-item', 'ri', 'rm', 'rmdir', 'sc', 'touch', 'unlink'):
			pos = [s for a in (getattr(inv, 'args', ()) or ()) if (s := str(a).strip()) and (not s.startswith('-'))]
			r = (not pos) or (not allow_temp) or any((not (cls.__is_temp_unresolved(a) or (None is not (p := trk.resolve_target(a)) and cls.is_system_temp_path(p, proj))) for a in pos))
		else:
			r = False
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__check_shell_readonly()`
	@staticmethod
	def __is_mutating_git_inv(inv: Any) -> bool:
		args = list(map(str, getattr(inv, 'args', ()) or ())) if 'git' == str(getattr(inv, 'executable', '') or '').strip().lower() else []
		sub_i = next((i for i, a in enumerate(args) if (not a.startswith('-')) and (0 == i or args[i - 1] not in ('--git-dir', '--work-tree', '-C'))), len(args))
		return bool(args) if (not args) or any((a in ('--config-env', '--output', '-c') or a.startswith(('--config-env=', '--output=')) or (i < sub_i and a.startswith('-c')) for i, a in enumerate(args))) else ((args[sub_i].lower() not in ('blame', 'cat-file', 'check-ignore', 'describe', 'diff', 'diff-files', 'diff-index', 'diff-tree', 'for-each-ref', 'grep', 'log', 'ls-files', 'ls-remote', 'ls-tree', 'merge-base', 'name-rev', 'rev-list', 'rev-parse', 'shortlog', 'show', 'show-ref', 'status', 'version')) if sub_i < len(args) else (not any((a in ('--help', '--version', '-h', '-v') for a in args))))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__eval_path_call()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__eval_path_expr()`
	@staticmethod
	def __is_safe_rel_part(raw: str | None) -> bool:
		return bool(n := str(raw or '').replace('\\', '/')) and (not n.startswith('/')) and (not (2 <= len(n) and ':' == n[1])) and ('..' not in n.split('/'))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__inv_mutates_non_temp()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__shell_targets_blocked()`
	@staticmethod
	def __is_temp_unresolved(raw_tok: str) -> bool:
		return (n := str(raw_tok or '').strip().strip('\'"').replace('\\', '/')).lower().startswith(('$env:temp', '$env:tmp', '$temp', '$tmp', '%temp%', '%tmp%', '/tmp/', '/var/tmp/')) and ('..' not in n.split('/')) and ('%2e%2e' not in n.lower())
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__call_writes_non_temp()`
	@classmethod
	def __mut_targets(cls, node: Any, fname: str) -> list[Any]:
		import ast
		fn = node.func
		return [node.args[1] if 2 <= len(node.args) else {k.arg: k.value for k in node.keywords}.get('dst')] if fname in ('copy', 'copy2', 'copyfile', 'copytree') else ((tgts if 2 == len(tgts := ([fn.value, *node.args[:1]] if isinstance(fn, ast.Attribute) and 1 == len(node.args) else list(node.args[:2]))) else []) if fname in ('hardlink_to', 'link', 'move', 'rename', 'replace', 'symlink', 'symlink_to') else ([node.args[0] if node.args else None] if isinstance(fn, ast.Name) or (isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in ('nt', 'os', 'posix', 'shutil')) else [fn.value]))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__normalized_calls()`
	@classmethod
	def __norm_single_call(cls, name: str, eff: dict) -> tuple[str, dict]:
		pick = lambda ks: next((eff[k] for k in ks if isinstance(eff.get(k), str) and eff[k]), None)
		if 'Path' not in eff and None is not (p := pick(('filePath', 'file_path', 'TargetFile', 'AbsolutePath', 'path'))):
			eff['Path'] = p
		if name in cls.SHELL_TOOLS:
			eff.setdefault('CommandLine', pick(('command', 'cmd')) or '')
			r = ('run_command', eff)
		elif name in ('write', 'write_file', 'write_to_file'):
			eff.setdefault('Content', pick(('content', 'CodeContent')) or '')
			r = ('write_file', eff)
		elif name in ('edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content'):
			eff.setdefault('Replacement', pick(('newString', 'new_string', 'ReplacementContent', 'content')) or '\n'.join((str(it.get('Replacement') or it.get('ReplacementContent') or '') for lk in ('Edits', 'ReplacementChunks') for it in (eff.get(lk) or ()) if isinstance(it, Mapping))))
			r = ('edit_file', eff)
		else:
			r = ('read_file', eff) if name in ('read', 'read_file', 'view_file') else (name, eff)
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__run_preserved_modules()`
	@classmethod
	def __normalized_calls(cls, name: str, args: dict, payload: dict) -> list[tuple[str, dict]]:
		eff = dict(args) if isinstance(args, dict) else {}
		if name not in ('apply_patch', 'patch'):
			r = [cls.__norm_single_call(name, eff)]
		else:
			from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
			raw_p = next((str(eff[k]) for k in ('patchText', 'input', 'patch', 'diff') if eff.get(k)), '')
			r = [('edit_file', {**eff, 'Path': tp, 'Replacement': raw_p}) for tp in AppWriteContentProjector.target_paths(name, eff, payload)] or [('edit_file', {**eff, 'Replacement': raw_p})]
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__call_writes_non_temp()`
	@classmethod
	def __open_writes_non_temp(cls, node: Any, pvars: dict[str, tuple[bool, str | None]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		import ast
		fn, kws = (node.func, {k.arg: k.value for k in node.keywords})
		is_mod = isinstance(fn, ast.Attribute) and isinstance(fn.value, ast.Name) and fn.value.id in ('builtins', 'codecs', 'io', 'os')
		is_pm = isinstance(fn, ast.Attribute) and (not is_mod)
		path_e, m_node = (fn.value if is_pm else (node.args[0] if node.args else (kws.get('file') or kws.get('path'))), node.args[0 if is_pm else 1] if (0 if is_pm else 1) < len(node.args) else kws.get('mode'))
		return ((is_mod and 'os' == fn.value.id) or (isinstance(m_node, ast.Constant) and isinstance(m_node.value, str) and any((ch in m_node.value for ch in ('+', 'a', 'w', 'x')))) or (None is not m_node and (not isinstance(m_node, ast.Constant)))) and (not cls.__arg_is_temp(path_e, pvars, ctx))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.check_agent_freestyle_enable()`
	@staticmethod
	def __py_invokes_freestyle_enable(code: str) -> bool:
		import ast
		try:
			toks = {t for n in ast.walk(ast.parse(code)) for t in ((n.id.lower(),) if isinstance(n, ast.Name) else ((n.attr.lower(),) if isinstance(n, ast.Attribute) else ((n.value.lower(),) if isinstance(n, ast.Constant) and isinstance(n.value, str) else (tuple(((a.name or '').lower().rsplit('.', 1)[-1] for a in n.names)) if isinstance(n, (ast.Import, ast.ImportFrom)) else ()))))}
			r = any(('freestyle-enable' in t for t in toks)) or (any((t in toks for t in ('freestyleoverridecli', 'freestyleoverridestore'))) and any((t in toks for t in ('enable', 'exec_enable', 'getattr', 'trigger_source'))))
		except SyntaxError:
			r = 'freestyle-enable' in (low := code.lower()) or (('freestyleoverridestore' in low or 'freestyleoverridecli' in low) and any((k in low for k in ('enable', 'exec_enable', 'getattr', 'trigger_source'))))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__db_child_agent()`
	@staticmethod
	def __query_db_agent(db_p: Path, sql: str, cid: str) -> str:
		r = ''
		if db_p.is_file():
			import contextlib, sqlite3
			try:
				with contextlib.closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					r = str(row[1]).strip().lower() if None is not (row := conn.execute(sql, (cid,)).fetchone()) and str(row[0] or '').strip() and row[1] else ''
			except (OSError, sqlite3.Error):
				r = ''
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.fast_path_decision()`
	@classmethod
	def __run_preserved_modules(cls, mod_keys: tuple[str, ...], call: tuple[str, dict, dict], loader: Callable[[str], dict | None]) -> dict[str, str]:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		calls, payload, r = (cls.__normalized_calls(call[0], call[1], call[2]), call[2], {'decision': 'allow'})
		for mkey in mod_keys:
			known = PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get(mkey)
			for tname, targs in calls:
				if (None is known or any((tname.startswith(pat[:-1]) if pat.endswith('*') else tname == pat for pat in known))) and None is not (entry := loader(mkey)) and (err := entry['check'](tname, targs, payload)):
					r = {'decision': 'deny', 'reason': f"REJECTED ({entry['name']}): {err}"}
					break
			if 'allow' != r['decision']:
				break
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__bind_py_node()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__check_py_ast()`
	@classmethod
	def __scan_py_node(cls, node: Any, state: tuple[dict[str, tuple[bool, str | None]], set[str], set[str]], ctx: tuple[Path | None, Path | None, bool]) -> bool:
		import ast
		if None is node:
			r = False
		elif isinstance(node, ast.ImportFrom):
			state[2].update((al.asname or al.name for al in node.names if 'open' == al.name))
			state[1].update((al.asname or al.name for al in node.names if al.name in cls.__PY_MUTATE_FUNCS))
			r = False
		elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.withitem)):
			r = cls.__bind_py_node(node, state, ctx)
		else:
			r = (isinstance(node, ast.Call) and cls.__call_writes_non_temp(node, state, ctx)) or any((cls.__scan_py_node(ch, state, ctx) for ch in ast.iter_child_nodes(node)))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__check_shell_readonly()`
	@classmethod
	def __shell_targets_blocked(cls, cmd: str, conc: list[Path], unres: list[str], ctx: tuple[Path | None, bool]) -> bool:
		from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
		return bool(conc) or bool(unres) or ReviewerCallFilter.is_unsafe_reviewer_command(cmd) if ctx[1] else (any((not cls.is_system_temp_path(p, ctx[0]) for p in conc)) or any((not cls.__is_temp_unresolved(t) for t in unres)))
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.is_unsafe_shell_command()`
	# @used-by :meth:`FreestyleReadOnlyGuard.fast_path_decision()`
	# @used-by tests/141–160/154.py::T154::t1
	# @used-by tests/141–160/154.py::T154::t12
	@classmethod
	def check_agent_freestyle_enable(cls, name: str, args: Mapping[str, Any] | None) -> str | None:
		r: str | None = None
		if name in cls.SHELL_TOOLS and (cmd := str((args or {}).get('CommandLine') or (args or {}).get('command') or (args or {}).get('cmd') or '')) and ('freestyle' in (low := cmd.lower()) or 'exec_enable' in low or ('$' in cmd and 'enable' in low)):
			from Df.Harness.Command.CommandParser import CommandParser
			invs = CommandParser.parse_all(cmd) + (CommandParser.parse_all(exp) if (exp := CommandParser.expand_local_vars(cmd)) != cmd else [])
			hdocs = cls.__extract_heredocs(cmd) if any((getattr(i, 'has_heredoc', False) for i in invs)) else []
			for inv in invs:
				hit, py_src = (CommandParser.classify_invocation(inv), [str(inv.python_target or '')] if inv.is_python and 'inline_code' == inv.python_target_kind else (hdocs if inv.is_python and getattr(inv, 'has_heredoc', False) else []))
				if (None is not hit and hit[0] in ('harness', 'upwork_project') and 'freestyle-enable' == hit[1]) or any((cls.__py_invokes_freestyle_enable(s) for s in py_src)):
					r = 'REJECTED (FREESTYLE-AGENT-ENABLE-GATE): Agent invocation of harness.py freestyle-enable is unconditionally prohibited; only the user may activate /df--freestyle.'
					break
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`Df.Harness.Arch.StrategistTracePolicy.StrategistTracePolicy.is_unsafe_shell_command()`
	# @used-by tests/141–160/154.py::T154::t10
	# @used-by tests/141–160/154.py::T154::t15
	# @used-by tests/141–160/154.py::T154::t17
	# @used-by tests/141–160/154.py::T154::t2
	# @used-by tests/141–160/154.py::T154::t3
	# @used-by tests/181–200/190.py::T190::t2
	# @used-by tests/181–200/190.py::T190::t4
	@classmethod
	def check_intrinsic(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None) -> str | None:
		return cls.__check_readonly(name, args, payload, releasing=False)
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :func:`agent_tools.gates.reviewer_isolation.check()`
	@classmethod
	def check_releasing_reviewer_strict(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None) -> str | None:
		return cls.__check_readonly(name, args, payload, releasing=True) if 'releasing_reviewer' == cls.classify_payload(payload) else None
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__is_user_freestyle()`
	# @used-by :meth:`FreestyleReadOnlyGuard.check_releasing_reviewer_strict()`
	# @used-by :meth:`FreestyleReadOnlyGuard.fast_path_decision()`
	# @used-by :meth:`FreestyleReadOnlyGuard.is_fast_path_payload()`
	# @used-by tests/141–160/154.py::T154::t16
	# @used-by tests/141–160/154.py::T154::t19
	# @used-by tests/141–160/154.py::T154::t5
	# @used-by tests/141–160/154.py::T154::t7
	# @used-by tests/161–180/175.py::T175::t1
	# @used-by tests/161–180/175.py::T175::t4
	# @used-by tests/161–180/175.py::T175::t7
	@classmethod
	def classify_payload(cls, payload: Mapping[str, Any] | None) -> str:
		r = 'strict'
		if isinstance(payload, Mapping):
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			_, tdir, cid = cls.__extract_workspace(payload)
			ptr = ActiveTurnPointer.read(tdir, cid) if None is not tdir and cid else None
			tags = cls.__collect_role_tags(payload, ptr, cid, ActivePolicyProjection.RELEASING_REVIEWER_ROLES | ActivePolicyProjection.INTRINSIC_FREESTYLE_ROLES)
			r = 'releasing_reviewer' if tags & ActivePolicyProjection.RELEASING_REVIEWER_ROLES else ('intrinsic_freestyle' if tags & ActivePolicyProjection.INTRINSIC_FREESTYLE_ROLES else cls.__classify_store_mode(tdir, cid, ptr))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.run()`
	# @used-by tests/141–160/154.py::T154::t11
	# @used-by tests/141–160/154.py::T154::t16
	# @used-by tests/141–160/154.py::T154::t18
	# @used-by tests/161–180/175.py::T175::t2
	# @used-by tests/161–180/175.py::T175::t3
	# @used-by tests/41–60/55.py
	@classmethod
	def fast_path_decision(cls, name: str, args: dict, payload: dict, *, loader: Callable[[str], dict | None]) -> dict[str, str] | None:
		if None is not (en_err := cls.check_agent_freestyle_enable(name, args)):
			r: dict[str, str] | None = {'decision': 'deny', 'reason': en_err}
		elif (mode := cls.classify_payload(payload)) not in cls.FAST_PATH_MODES:
			r = None
		else:
			# 2026-12-30
			# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
			# https://github.com/dmitry-ai/harness/issues/1351
			from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
			from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
			kept, rel = (GateEnforcementPolicy.freestyle_preserved_pre_tool_modules(), 'releasing_reviewer' == mode)
			err = None if mode in ('analytical', 'user_freestyle') else cls.__check_readonly(name, args, payload, releasing=rel)
			mods = tuple(sorted((kept - {'reviewer_isolation'}) if 'intrinsic_freestyle' == mode else kept))
			r = None if 'analytical' == mode and (not AnalyticalToolCallSpecification.allows_call(name, args, payload)) else ({'decision': 'deny', 'reason': f"REJECTED ({('FREESTYLE-READONLY-GATE', 'REVIEWER-ISOLATION-GATE')[rel]}): {err}"} if None is not err else cls.__run_preserved_modules(mods, (name, args, payload), loader))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`Df.Harness.Hook.PostToolDeltaHook.PostToolDeltaHook.evaluate()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.run()`
	# @used-by tests/161–180/175.py::T175::t1
	# @used-by tests/161–180/175.py::T175::t2
	@classmethod
	def is_fast_path_payload(cls, payload: Mapping[str, Any] | None) -> bool:
		# 2026-12-30
		# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
		# https://github.com/dmitry-ai/harness/issues/1351
		if 'analytical' == (mode := cls.classify_payload(payload)):
			from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
			r = AnalyticalToolCallSpecification.allows_payload(payload)
		else:
			r = mode in cls.FAST_PATH_MODES
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__arg_is_temp()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__inv_mutates_non_temp()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__shell_targets_blocked()`
	@classmethod
	def is_system_temp_path(cls, path: Path, project_root: Path | None=None) -> bool:
		# 2026-12-30
		# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
		# https://github.com/dmitry-ai/harness/issues/1351
		from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
		return AnalyticalToolCallSpecification.is_system_temp_path(path, project_root)