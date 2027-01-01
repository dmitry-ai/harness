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
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	FAST_PATH_MODES = frozenset({'analytical', 'emergency', 'intrinsic_freestyle', 'releasing_reviewer', 'user_freestyle'})
	MUTATING_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	PATH_KEYS = ('AbsolutePath', 'Cwd', 'DirectoryPath', 'Path', 'SearchPath', 'TargetFile', 'filePath', 'file_path', 'path', 'workdir')
	# 2027-01-01
	# "Record PRETOOL-MUTATION-BYPASS only on mutating Emergency tool calls in FreestyleReadOnlyGuard":
	# https://github.com/dmitry-ai/harness/issues/1642
	PRETOOL_MUTATION_GATE = 'PRETOOL-MUTATION-BYPASS'
	READ_TOOLS = frozenset({'find_by_name', 'glob', 'grep', 'grep_search', 'list_dir', 'read', 'read_file', 'view_file'})
	REVIEWER_ISOLATION_TOOLS = frozenset({'apply_patch', 'bash', 'edit', 'edit_file', 'exec', 'exec_command', 'multi_replace_file_content', 'patch', 'read', 'read_file', 'replace_file_content', 'run_command', 'shell', 'view_file', 'write', 'write_file', 'write_to_file'})
	SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
	__EC_SHELL_TOKENS = ('arch-dispatch', 'arch-prepare', 'arch_dispatch', 'arch_prepare')
	__HARNESS_CORE_ROOT = Path(__file__).resolve().parents[4]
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
	# @used-by :meth:`FreestyleReadOnlyGuard.__classify_with_emergency()`
	@classmethod
	def __classify_store_mode(cls, tdir: Path | None, cid: str, ptr: Mapping[str, Any] | None=None) -> tuple[str, dict[str, Any] | None]:
		r: tuple[str, dict[str, Any] | None] = ('strict', None)
		if None is not tdir and cid:
			# 2026-12-31
			# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
			# https://github.com/dmitry-ai/harness/issues/1474
			em_rec = cls.__load_active_emergency(tdir, cid, ptr)
			if None is not em_rec:
				r = ('emergency', em_rec)
			else:
				from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
				from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
				owner, intrinsic, blocked = ActivePolicyProjection.resolve_freestyle_owner(tdir, cid, first_ptr=ptr)
				eff = ActivePolicyProjection.resolve_handoff_turns_dir(tdir, owner) if owner and (not blocked) and (owner != cid or not isinstance(ptr, Mapping) or bool(str(ptr.get('handoff_target_root') or '').strip())) else tdir
				mode = 'intrinsic_freestyle' if intrinsic else ('user_freestyle' if (not blocked) and bool(owner) and (None is not FreestyleOverrideStore.load_active(tdir, owner) or (eff != tdir and None is not FreestyleOverrideStore.load_active(eff, owner))) else ('analytical' if (not blocked) and bool(owner) and ActivePolicyProjection.resolve_analytical_owner(tdir, cid, first_ptr=ptr) else 'strict'))
				r = (mode, None)
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestyleReadOnlyGuard.classify_payload()`
	# @used-by :meth:`FreestyleReadOnlyGuard.fast_path_decision()`
	@classmethod
	def __classify_with_emergency(cls, payload: Mapping[str, Any] | None) -> tuple[str, dict[str, Any] | None]:
		r: tuple[str, dict[str, Any] | None] = ('strict', None)
		if isinstance(payload, Mapping):
			from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
			from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
			_, tdir, cid = cls.__extract_workspace(payload)
			ptr = ActiveTurnPointer.read(tdir, cid) if None is not tdir and cid else None
			tags = cls.__collect_role_tags(payload, ptr, cid, ActivePolicyProjection.RELEASING_REVIEWER_ROLES | ActivePolicyProjection.INTRINSIC_FREESTYLE_ROLES)
			r = ('releasing_reviewer', None) if tags & ActivePolicyProjection.RELEASING_REVIEWER_ROLES else (('intrinsic_freestyle', None) if tags & ActivePolicyProjection.INTRINSIC_FREESTYLE_ROLES else cls.__classify_store_mode(tdir, cid, ptr))
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`FreestyleReadOnlyGuard.__classify_with_emergency()`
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
	# @used-by :meth:`FreestyleReadOnlyGuard.__classify_with_emergency()`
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
			# 2026-12-31
			# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
			# https://github.com/dmitry-ai/harness/issues/1474
			from Df.Harness.Gate.FreestylePyAstScanner import FreestylePyAstScanner
			bodies = [str(inv.python_target or '')] if 'inline_code' == inv.python_target_kind else cls.__extract_heredocs(cmd)
			r = (not bodies) or any((FreestylePyAstScanner.check_py_ast(b, (trk.resolve_target('.'), proj, allow_temp)) for b in bodies))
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
	# 2027-01-01
	# "Record PRETOOL-MUTATION-BYPASS only on mutating Emergency tool calls in FreestyleReadOnlyGuard":
	# https://github.com/dmitry-ai/harness/issues/1642
	# @used-by :meth:`FreestyleReadOnlyGuard.fast_path_decision()`
	@classmethod
	def __is_mutating_emergency_call(cls, name: str, args: Mapping[str, Any] | None, payload: Mapping[str, Any] | None) -> bool:
		if name in cls.READ_TOOLS:
			r = False
		elif name in cls.MUTATING_TOOLS:
			r = True
		else:
			from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
			r = not AnalyticalToolCallSpecification.allows_call(name, args or {}, payload)
		return r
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
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestyleReadOnlyGuard.__run_preserved_modules()`
	@staticmethod
	def __invoke_preserved_mod(entry: dict, call: tuple[str, dict, dict], mode: str, mkey: str) -> str | None:
		if 'emergency' == mode and mkey in ('browser_mcp', 'cdp_bypass'):
			from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
			with EmergencyOverrideStore.suspend_emergency_overlay():
				r = entry['check'](call[0], call[1], call[2])
		else:
			r = entry['check'](call[0], call[1], call[2])
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestyleReadOnlyGuard.__classify_store_mode()`
	@staticmethod
	def __load_active_emergency(tdir: Path, cid: str, ptr: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		if isinstance(ptr, Mapping) and 'primary' == str(ptr.get('role') or '').strip().lower() and (not str(ptr.get('parent_cid') or '').strip()) and (not str(ptr.get('handoff_target_root') or '').strip()):
			r = EmergencyOverrideStore.load_active(tdir, cid) if str(ptr.get('agent') or '').strip().lower() not in ActivePolicyProjection.NON_PRIMARY_ROLES else None
		else:
			em_owner, em_blocked = ActivePolicyProjection.resolve_emergency_owner(tdir, cid)
			em_eff = ActivePolicyProjection.resolve_handoff_turns_dir(tdir, em_owner) if em_owner and (not em_blocked) else tdir
			r = None if em_blocked or (not em_owner) else (EmergencyOverrideStore.load_active(tdir, em_owner) or (None if em_eff == tdir else EmergencyOverrideStore.load_active(em_eff, em_owner)))
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestyleReadOnlyGuard.__run_preserved_modules()`
	@classmethod
	def __needs_preserved_mod(cls, mkey: str, tname: str, targs: dict, known: frozenset[str] | None) -> bool:
		matches = None is known or any((tname.startswith(pat[:-1]) if pat.endswith('*') else tname == pat for pat in known))
		if (not matches) or ('journal_write' == mkey and tname in cls.READ_TOOLS):
			r = False
		elif 'epistemic_convergence' == mkey and tname in cls.SHELL_TOOLS:
			low = str(targs.get('CommandLine') or targs.get('command') or targs.get('cmd') or '').lower()
			r = any((tok in low for tok in cls.__EC_SHELL_TOKENS))
		else:
			r = True
		return r
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`FreestyleReadOnlyGuard.fast_path_decision()`
	@staticmethod
	def __preserved_mods_for_mode(mode: str, kept: frozenset[str]) -> tuple[str, ...]:
		base = kept - {'reviewer_isolation'}
		return tuple(sorted((base - {'journal_write'}) if 'emergency' == mode else base))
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
	def __run_preserved_modules(cls, mod_keys: tuple[str, ...], call: tuple[str, dict, dict], loader: Callable[[str], dict | None], *, mode: str='') -> dict[str, str]:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		calls, payload, r = (cls.__normalized_calls(call[0], call[1], call[2]), call[2], {'decision': 'allow'})
		for mkey in mod_keys:
			known = PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get(mkey)
			for tname, targs in calls:
				# 2026-12-31
				# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
				# https://github.com/dmitry-ai/harness/issues/1474
				if cls.__needs_preserved_mod(mkey, tname, targs, known) and None is not (entry := loader(mkey)) and (err := cls.__invoke_preserved_mod(entry, (tname, targs, payload), mode, mkey)):
					r = {'decision': 'deny', 'reason': f"REJECTED ({entry['name']}): {err}"}
					break
			if 'allow' != r['decision']:
				break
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
			# 2026-12-31
			# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
			# https://github.com/dmitry-ai/harness/issues/1474
			from Df.Harness.Gate.FreestylePyAstScanner import FreestylePyAstScanner
			invs = CommandParser.parse_all(cmd) + (CommandParser.parse_all(exp) if (exp := CommandParser.expand_local_vars(cmd)) != cmd else [])
			hdocs = cls.__extract_heredocs(cmd) if any((getattr(i, 'has_heredoc', False) for i in invs)) else []
			for inv in invs:
				hit, py_src = (CommandParser.classify_invocation(inv), [str(inv.python_target or '')] if inv.is_python and 'inline_code' == inv.python_target_kind else (hdocs if inv.is_python and getattr(inv, 'has_heredoc', False) else []))
				if (None is not hit and hit[0] in ('harness', 'upwork_project') and 'freestyle-enable' == hit[1]) or any((FreestylePyAstScanner.py_invokes_freestyle_enable(s) for s in py_src)):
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
	# @used-by :meth:`FreestyleReadOnlyGuard.is_fast_path_payload()`
	# @used-by tests/141–160/154.py::T154::t16
	# @used-by tests/141–160/154.py::T154::t19
	# @used-by tests/141–160/154.py::T154::t5
	# @used-by tests/141–160/154.py::T154::t7
	# @used-by tests/161–180/175.py::T175::t1
	# @used-by tests/161–180/175.py::T175::t4
	# @used-by tests/161–180/175.py::T175::t7
	# @used-by tests/201–220/206.py::T206::t2
	@classmethod
	def classify_payload(cls, payload: Mapping[str, Any] | None) -> str:
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		return cls.__classify_with_emergency(payload)[0]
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
		else:
			# 2026-12-31
			# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
			# https://github.com/dmitry-ai/harness/issues/1474
			mode, em_rec = cls.__classify_with_emergency(payload)
			if mode not in cls.FAST_PATH_MODES:
				r = None
			else:
				from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
				from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
				from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
				kept, rel, unres = (GateEnforcementPolicy.freestyle_preserved_pre_tool_modules(), 'releasing_reviewer' == mode, mode in ('emergency', 'user_freestyle'))
				err = None if unres or 'analytical' == mode else cls.__check_readonly(name, args, payload, releasing=rel)
				mods = cls.__preserved_mods_for_mode(mode, kept)
				r = None if 'analytical' == mode and (not AnalyticalToolCallSpecification.allows_call(name, args, payload)) else ({'decision': 'deny', 'reason': f"REJECTED ({('FREESTYLE-READONLY-GATE', 'REVIEWER-ISOLATION-GATE')[rel]}): {err}"} if None is not err else cls.__run_preserved_modules(mods, (name, args, payload), loader, mode=mode))
				# 2027-01-01
				# "Record PRETOOL-MUTATION-BYPASS only on mutating Emergency tool calls in FreestyleReadOnlyGuard":
				# https://github.com/dmitry-ai/harness/issues/1642
				if 'emergency' == mode and isinstance(r, dict) and 'allow' == r.get('decision') and cls.PRETOOL_MUTATION_GATE not in ((em_rec or {}).get('bypassed_gates') or ()) and cls.__is_mutating_emergency_call(name, args, payload):
					EmergencyOverrideStore.record_bypassed_for_payload(payload, cls.PRETOOL_MUTATION_GATE)
		return r
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	# @used-by :meth:`Df.Harness.Hook.PostToolDeltaHook.PostToolDeltaHook.evaluate()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.run()`
	# @used-by tests/101–120/111.py::T111::t13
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
	# @used-by :meth:`FreestyleReadOnlyGuard.__inv_mutates_non_temp()`
	# @used-by :meth:`FreestyleReadOnlyGuard.__shell_targets_blocked()`
	@classmethod
	def is_system_temp_path(cls, path: Path, project_root: Path | None=None) -> bool:
		# 2026-12-30
		# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
		# https://github.com/dmitry-ai/harness/issues/1351
		from Df.Harness.Gate.AnalyticalToolCallSpecification import AnalyticalToolCallSpecification
		return AnalyticalToolCallSpecification.is_system_temp_path(path, project_root)