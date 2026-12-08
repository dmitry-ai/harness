# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
from __future__ import annotations
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager, suppress
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse
import json
import os
import re
import sqlite3
_OVERLAY_CANDIDATES = ('.agents/paths.json', '_/\ua616/paths.json', '\ua616/paths.json')
_REDIRECTING_PATH_KEYS = frozenset({'agent_dir', 'data_dir', 'meta_dir', 'turns_dir'})
_REDIRECTING_VAR_KEYS = frozenset({'AGENT_DIR', 'AGENT_DIR_NAME', 'DATA_DIR', 'DATA_DIR_NAME', 'META_DIR_NAME', 'PROJECT_META_ROOT', 'TURNS_DIR'})
_SAFE_DEFAULT_PROFILES = frozenset({'default', 'server', 'upwork', 'v2', 'v2_software', 'v2_upwork'})
_SAFE_DUAL_PROFILES = frozenset({'dual_repo'})
_SAFE_ID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
_TRANSCRIPT_UUID_RE = re.compile(r'(?:^|[/\\])brain[/\\]([a-f0-9-]{36})(?:[/\\]|$)', re.IGNORECASE)
_UUID_RE = re.compile(r'[a-f0-9-]{36}')
class ActiveTurnPointer:
	SUFFIX = '-active-context.json'
	__SCOPED_CONTEXT: ContextVar[dict[tuple[str, str, str, str, str, int], dict[str, Any] | None] | None] = ContextVar('df_active_turn_pointer_scoped_context', default=None)
	# @used-by :meth:`ActiveTurnPointer.write()`
	@staticmethod
	def __atomic_write_json(path: Path, data: Mapping[str, Any]) -> Path | None:
		r: Path | None = None
		if not ActiveTurnPointer.__is_link(path):
			tmp = path.parent / f'.{path.name}.{os.getpid()}.{os.urandom(4).hex()}.tmp'
			try:
				path.parent.mkdir(parents=True, exist_ok=True)
				with os.fdopen(os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as fh:
					fh.write((json.dumps(data, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				os.replace(tmp, path)
				r = path
			except OSError:
				with suppress(OSError):
					tmp.unlink(missing_ok=True)
		return r
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	# @used-by :meth:`ActiveTurnPointer.__primary_binding()`
	@staticmethod
	def __build_binding(canon_root: Path, turns_dir: Path, turn_key: str, session_id: str, *, backend: Path | None, t_path: Path | None, native_start_step: int | None, handoff_target_root: Path | None, launcher_turns_dir: Path | None, turn_id: str | None, rows: list[Mapping[str, Any]]) -> dict[str, Any]:
		return {'backend': backend, 'canon_root': canon_root, 'handoff_target_root': handoff_target_root, 'launcher_turns_dir': launcher_turns_dir, 'log_file': t_path, 'native_start_step': native_start_step, 'rows': rows, 'session_id': session_id, 't_path': t_path, 'turn_id': turn_id, 'turn_key': turn_key, 'turns_dir': turns_dir}
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	@classmethod
	def __cache_fallback_pointers(cls, orig_turns: Path, binding: dict[str, Any]) -> None:
		turns_dir, cid, tk, ps = (binding['turns_dir'], binding['session_id'], binding['turn_key'], lambda p: str(p.resolve()) if None is not p else None)
		doc = {'backend': ps(binding['backend']), 'canon_root': str(binding['canon_root'].resolve()), 'conversation_id': cid, 'handoff_target_root': ps(binding['handoff_target_root']), 'launcher_turns_dir': ps(binding['launcher_turns_dir']), 'native_start_step': binding['native_start_step'], 'role': 'primary', 'schema_version': 1, 'state_sig': cls.__state_sig(turns_dir / f'{tk}.json'), 't_path': ps(binding['t_path']), 'turn_id': binding['turn_id'], 'turn_key': tk, 'turns_dir': str(turns_dir.resolve())}
		for target_dir in (turns_dir, orig_turns):
			if target_dir.is_dir() and (target_dir is turns_dir or target_dir.resolve() != turns_dir.resolve()):
				cls.write(target_dir, cid, doc)
	# @used-by :meth:`ActiveTurnPointer.resolve_turn_context()`
	@classmethod
	def __extract_payload_context(cls, payload: Mapping[str, Any]) -> tuple[str, Path | None, Path | None]:
		t_raw = str(payload.get('transcriptPath') or '').strip()
		cid = str(payload.get('conversationId') or payload.get('sessionId') or '').strip().lower()
		m = _TRANSCRIPT_UUID_RE.search(t_raw) if (not _UUID_RE.fullmatch(cid)) and t_raw else None
		cid = m.group(1).lower() if None is not m else cid
		ws = payload.get('workspacePaths')
		cwd_raw = str(payload.get('cwd') or '').strip() or (ws[0].strip() if isinstance(ws, list) and 1 == len(ws) and isinstance(ws[0], str) else '')
		return (cid if _UUID_RE.fullmatch(cid) else '', cls.__path_from_raw(cwd_raw) if cwd_raw else None, cls.__path_from_raw(t_raw) if t_raw else None)
	# @used-by :meth:`ActiveTurnPointer.__resolve_fallback()`
	@classmethod
	def __fallback_binding(cls, ctx: dict[str, Any], payload: Mapping[str, Any], log_f: Path | None, rows: list[Mapping[str, Any]]) -> dict[str, Any] | None:
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
		sid, backend = (ctx['session_id'], ctx['backend'])
		db_step = cls.__latest_user_step(ctx['conversations_dir'] / f'{sid}.db') if ctx.get('conversations_dir') else None
		eff_u = max(filter(lambda v: None is not v, (db_step, cls.__last_user_step(rows))), default=None)
		orig_turns, canon_root, turns_dir, matched, h_root, l_turns = cls.__resolve_routed_fallback(ctx, log_f, rows, eff_u)
		matched_key = str((matched or {}).get('key') or '').strip()
		has_ag = None is not backend and ((backend / 'conversation_summaries.db').is_file() or (backend / 'conversations' / f'{sid}.db').is_file())
		derived = (dfh_expected_turn_key(backend, sid, eff_u) if has_ag else f'{sid}-{eff_u}') if None is not eff_u else ''
		turn_key = matched_key or str(payload.get('turnKey') or payload.get('turn_key') or '').strip() or derived
		r: dict[str, Any] | None = None
		if turn_key:
			turn_id = str((matched or {}).get('native_turn_id') or '').strip() or (None if None is eff_u else f'ag-{sid}-{eff_u}')
			r = cls.__build_binding(canon_root, turns_dir, turn_key, sid, backend=backend, t_path=log_f or ctx['t_path'], native_start_step=eff_u, handoff_target_root=h_root, launcher_turns_dir=l_turns, turn_id=turn_id, rows=rows)
			if matched_key and 'delivered' != (matched or {}).get('status'):
				cls.__cache_fallback_pointers(orig_turns, r)
		return r
	# @used-by :meth:`ActiveTurnPointer.__follow_fast_handoff()`
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast()`
	@classmethod
	def __fast_turns_dir(cls, start_root: Path) -> tuple[Path, Path] | None:
		cur = cls.__unwrap_project_root(start_root)
		dual_dir, def_dir = (cur / '_/\ua616/data/turns', cur / '\ua616/data/turns')
		is_dual = dual_dir.is_dir() or (cur / '_/\ua616').exists() or (cur / '_/\ua66e').exists() or ((cur / '_').is_dir() and (cur / 'code').is_dir())
		ovs = [cur / rel for rel in _OVERLAY_CANDIDATES if (cur / rel).exists() or cls.__is_link(cur / rel)]
		if os.environ.get('HARNESS_PATHS_FILE', '').strip() or (ovs and (1 != len(ovs) or (not cls.__overlay_allows(ovs[0], is_dual=is_dual)))):
			r: tuple[Path, Path] | None = None
		elif is_dual:
			r = (cur, dual_dir) if dual_dir.is_dir() and (not any((cls.__is_link(s) for s in (cur / '_', cur / '_/\ua616', cur / '_/\ua616/data', dual_dir)))) else None
		else:
			r = (cur, def_dir) if def_dir.is_dir() and (not any((cls.__is_link(s) for s in (cur / '\ua616', cur / '\ua616/data', def_dir)))) else None
		return r
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast_handoff()`
	@classmethod
	def __follow_fast_handoff(cls, ptr: Mapping[str, Any], cid: str, turns_dir: Path, step: int | None, tk: str, h_raw: str, launcher: Path | None) -> tuple[Path, Path, str, Path | None, Path | None] | None:
		r: tuple[Path, Path, str, Path | None, Path | None] | None = None
		t_found = cls.__fast_turns_dir(Path(h_raw).resolve())
		if None is not t_found:
			t_canon, t_turns = t_found
			cross_dir = t_turns.resolve() != turns_dir.resolve()
			t_ptr = cls.read(t_turns, cid) if cross_dir else None
			eff_tk = (str(t_ptr.get('turn_key') or '').strip() if isinstance(t_ptr, dict) and 'primary' == t_ptr.get('role') and step == t_ptr.get('native_start_step') else '') or tk
			if (not (cross_dir and None is t_ptr and (t_turns / f'{eff_tk}.json').is_file())) and cls.__state_file_fresh(t_turns, eff_tk, t_ptr or ptr, require_unhanded=False):
				r = (t_canon, t_turns, eff_tk, t_canon, launcher or turns_dir)
		return r
	# @used-by :meth:`ActiveTurnPointer.__primary_binding()`
	@classmethod
	def __is_fresh_primary(cls, ptr: Mapping[str, Any], cid: str, backend: Path | None, active_backend: Path | None) -> tuple[bool, int | None]:
		step = ptr.get('native_start_step') if isinstance(ptr.get('native_start_step'), int) and (not isinstance(ptr.get('native_start_step'), bool)) else None
		ptr_be = Path(str(ptr['backend']).strip()).resolve() if str(ptr.get('backend') or '').strip() else None
		be_ok = None is not backend and (None is active_backend or None is ptr_be or active_backend == ptr_be)
		live = cls.__latest_user_step(backend / 'conversations' / f'{cid}.db') if be_ok and None is not step else None
		return (None is not live and live == step, step)
	# @used-by :meth:`ActiveTurnPointer.__atomic_write_json()`
	# @used-by :meth:`ActiveTurnPointer.__fast_turns_dir()`
	# @used-by :meth:`ActiveTurnPointer.__overlay_allows()`
	# @used-by :meth:`ActiveTurnPointer.read()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	@staticmethod
	def __last_user_step(rows: list[Mapping[str, Any]]) -> int | None:
		steps = [row.get('step_index') if isinstance(row.get('step_index'), int) and (not isinstance(row.get('step_index'), bool)) else idx for idx, row in enumerate(rows) if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type')]
		return steps[-1] if steps else None
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	# @used-by :meth:`ActiveTurnPointer.__is_fresh_primary()`
	@staticmethod
	def __latest_user_step(conv_db: Path) -> int | None:
		r: int | None = None
		if conv_db.is_file():
			with suppress(Exception), closing(sqlite3.connect(conv_db.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
				row = conn.execute('SELECT MAX(idx) FROM steps WHERE step_type=14 AND status IN (3,5)').fetchone()
				r = int(row[0]) if row and None is not row[0] else None
		return r
	# @used-by :meth:`ActiveTurnPointer.__fast_turns_dir()`
	@classmethod
	def __overlay_allows(cls, ov_p: Path, *, is_dual: bool) -> bool:
		ov = None
		if (not cls.__is_link(ov_p)) and (not cls.__is_link(ov_p.parent)) and ov_p.is_file():
			with suppress(OSError, ValueError):
				ov = json.loads(ov_p.read_text(encoding='utf-8-sig'))
		paths_v, vars_v = (ov.get('paths'), ov.get('variables')) if isinstance(ov, dict) else (None, None)
		return isinstance(ov, dict) and False is not ov.get('tracked') and (not ov.get('extends')) and ('profile' not in ov or ov.get('profile') in (_SAFE_DUAL_PROFILES if is_dual else _SAFE_DEFAULT_PROFILES)) and (None is paths_v or (isinstance(paths_v, dict) and (not _REDIRECTING_PATH_KEYS.intersection(paths_v)))) and (None is vars_v or (isinstance(vars_v, dict) and (not _REDIRECTING_VAR_KEYS.intersection(vars_v))))
	# @used-by :meth:`ActiveTurnPointer.__extract_payload_context()`
	@staticmethod
	def __path_from_raw(raw: str) -> Path:
		is_uri = raw.lower().startswith('file://')
		p_str = unquote(urlparse(raw).path) if is_uri else raw
		return Path(p_str[1:] if is_uri and 3 <= len(p_str) and '/' == p_str[0] and ':' == p_str[2] else p_str).resolve()
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast()`
	@classmethod
	def __primary_binding(cls, ptr: Mapping[str, Any], cid: str, found: tuple[Path, Path], t_path: Path | None, backend_override: Path | None) -> tuple[bool, dict[str, Any] | None]:
		active_be = Path(backend_override).resolve() if None is not backend_override else (t_path.parents[4].resolve() if None is not t_path and 5 <= len(t_path.parents) and 'brain' == t_path.parents[3].name else None)
		ptr_be = str(ptr.get('backend') or '').strip()
		backend = active_be or (Path(ptr_be).resolve() if ptr_be else None)
		fresh, step = cls.__is_fresh_primary(ptr, cid, backend, active_be)
		resolved = cls.__resolve_fast_handoff(ptr, cid, found[0], found[1], step) if fresh else None
		if None is resolved:
			r: tuple[bool, dict[str, Any] | None] = (False, None)
		else:
			eff_canon, eff_turns, eff_tk, eff_handoff, eff_launcher = resolved
			ptr_tp = str(ptr.get('t_path') or '').strip()
			turn_id = str(ptr.get('turn_id') or '').strip() or (None if None is step else f'ag-{cid}-{step}')
			r = (True, cls.__build_binding(eff_canon, eff_turns, eff_tk, cid, backend=backend, t_path=t_path or (Path(ptr_tp).resolve() if ptr_tp else None), native_start_step=step, handoff_target_root=eff_handoff, launcher_turns_dir=eff_launcher, turn_id=turn_id, rows=[]))
		return r
	# @used-by :meth:`ActiveTurnPointer.resolve_turn_context()`
	@classmethod
	def __resolve_fallback(cls, payload: Mapping[str, Any], raw_root: Path | None, *, backend_override: Path | None, settings_fn: Any) -> dict[str, Any] | None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
		unwrapped = cls.__unwrap_project_root(raw_root) if None is not raw_root else None
		eff_pay = {**payload, 'cwd': str(unwrapped)} if None is not unwrapped and unwrapped != raw_root else dict(payload)
		ctx = WorkspaceContextFacade.resolve_hook_context(eff_pay, backend_override=backend_override, settings_fn=settings_fn, allow_transcript_fast_paths=True)
		r: dict[str, Any] | None = None
		if None is not ctx:
			logs = ctx['brain_dir'] / ctx['session_id'] / '.system_generated/logs'
			log_f = ctx['t_path'] if None is not ctx['t_path'] and ctx['t_path'].is_file() else next(filter(Path.is_file, (logs / 'transcript_full.jsonl', logs / 'transcript.jsonl')), None)
			r = cls.__fallback_binding(ctx, payload, log_f, TraceEventCache(log_f, cwd=ctx['canon_root']).run() if None is not log_f else [])
		return r
	# @used-by :meth:`ActiveTurnPointer.resolve_turn_context()`
	@classmethod
	def __resolve_fast(cls, cid: str, raw_root: Path, t_path: Path | None, *, backend_override: Path | None) -> tuple[bool, dict[str, Any] | None]:
		found = cls.__fast_turns_dir(raw_root)
		ptr = cls.read(found[1], cid) if None is not found else None
		role = str(ptr.get('role') or '').strip().lower() if None is not ptr else ''
		return (True, None) if 'child' == role else (cls.__primary_binding(ptr, cid, found, t_path, backend_override) if 'primary' == role and None is not found and None is not ptr else (False, None))
	# @used-by :meth:`ActiveTurnPointer.__primary_binding()`
	@classmethod
	def __resolve_fast_handoff(cls, ptr: Mapping[str, Any], cid: str, root_dir: Path, turns_dir: Path, step: int | None) -> tuple[Path, Path, str, Path | None, Path | None] | None:
		r: tuple[Path, Path, str, Path | None, Path | None] | None = None
		tk, h_raw, l_raw = (str(ptr.get('turn_key') or '').strip(), str(ptr.get('handoff_target_root') or '').strip(), str(ptr.get('launcher_turns_dir') or '').strip())
		launcher = Path(l_raw).resolve() if l_raw else None
		if tk:
			if h_raw:
				r = cls.__follow_fast_handoff(ptr, cid, turns_dir, step, tk, h_raw, launcher)
			elif cls.__state_file_fresh(turns_dir, tk, ptr, require_unhanded=True):
				c_raw = str(ptr.get('canon_root') or '').strip()
				r = (Path(c_raw).resolve() if c_raw else root_dir, turns_dir, tk, None, launcher)
		return r
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	@staticmethod
	def __resolve_routed_fallback(ctx: dict[str, Any], log_file: Path | None, rows: list[Mapping[str, Any]], last_user: int | None) -> tuple[Path, Path, Path, dict | None, Path | None, Path | None]:
		from Df.Harness.lib import journal as dfh_journal
		from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state, dfh_resolve_handoff_target_root
		canon_root, sid = (ctx['canon_root'], ctx['session_id'])
		orig_turns = dfh_journal.dfh_turns_dir(canon_root)
		turns_dir, h_root, l_turns = (orig_turns, None, None)
		matched = dfh_resolve_active_turn_state(orig_turns, sid, last_user, rows=rows) if None is not last_user else None
		if isinstance(matched, dict) and 'handed_off' == matched.get('status') and None is not last_user:
			u_text = next((str(row.get('content') or '') for row in rows if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type') and last_user == row.get('step_index')), None)
			cand_h = dfh_resolve_handoff_target_root(orig_turns, sid, last_user, brain_dir=ctx['brain_dir'], conversations_dir=ctx['conversations_dir'], t_path=log_file, rows=rows, user_text=u_text)
			if None is cand_h:
				matched = None
			else:
				canon_root, turns_dir, h_root, l_turns = (cand_h, dfh_journal.dfh_turns_dir(cand_h), cand_h, orig_turns)
				matched = dfh_resolve_active_turn_state(turns_dir, sid, last_user, rows=rows, user_text=u_text)
		return (orig_turns, canon_root, turns_dir, matched, h_root, l_turns)
	# @used-by :meth:`ActiveTurnPointer.__follow_fast_handoff()`
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast_handoff()`
	@classmethod
	def __state_file_fresh(cls, turns_dir: Path, turn_key: str, ptr: Mapping[str, Any], *, require_unhanded: bool) -> bool:
		state_p, r = (turns_dir / f'{turn_key}.json', True)
		if state_p.is_file():
			sig = cls.__state_sig(state_p)
			if None is sig or sig != ptr.get('state_sig'):
				st = None
				with suppress(OSError, ValueError):
					st = json.loads(state_p.read_text(encoding='utf-8'))
				r = isinstance(st, dict) and st.get('status') not in (('delivered', 'handed_off') if require_unhanded else ('delivered',))
		elif None is not ptr.get('state_sig'):
			r = False
		return r
	# @used-by :meth:`ActiveTurnPointer.__cache_fallback_pointers()`
	# @used-by :meth:`ActiveTurnPointer.__state_file_fresh()`
	@staticmethod
	def __state_sig(path: Path) -> list[int] | None:
		r: list[int] | None = None
		with suppress(OSError):
			r = [(st := path.stat()).st_mtime_ns, st.st_size]
		return r
	# @used-by :meth:`ActiveTurnPointer.clear_if_turn_key()`
	@classmethod
	def __unlink_if_match(cls, turns_dir: Path | str, conversation_id: str, turn_key: str) -> dict[str, Any] | None:
		ptr, r = (cls.read(turns_dir, conversation_id), None)
		if isinstance(ptr, dict) and turn_key == str(ptr.get('turn_key') or '').strip():
			with suppress(OSError, ValueError):
				cls.pointer_path(turns_dir, conversation_id).unlink(missing_ok=True)
				r = ptr
		return r
	# @used-by :meth:`ActiveTurnPointer.__unwrap_project_root()`
	@staticmethod
	def __unwrap_dual_subdir(path: Path) -> Path:
		r = path
		for cur in (path, *path.parents):
			if cur.name in ('code', '_') and ((cur.parent / '_/\ua616').is_dir() or (cur.parent / '_/\ua66e').is_dir()):
				r = cur.parent.resolve()
				break
			if (cur / '.agents').exists() or (cur / '\ua616').exists() or (cur / '\ua66e').exists() or ((cur / '.git').exists() and cur.name not in ('code', '_')):
				break
		return r
	# @used-by :meth:`ActiveTurnPointer.__fast_turns_dir()`
	# @used-by :meth:`ActiveTurnPointer.__resolve_fallback()`
	@classmethod
	def __unwrap_project_root(cls, path: Path) -> Path:
		res = path.resolve()
		r, parts = (res, res.parts)
		for idx in range(len(parts) - 2):
			if ('\ua616', 'data', 'worktrees') == (parts[idx], parts[idx + 1].lower(), parts[idx + 2].lower()):
				base_idx = idx - 1 if 0 < idx and '_' == parts[idx - 1] else idx
				r = Path(*parts[:base_idx]).resolve() if 0 < base_idx else r
				break
			if idx + 3 < len(parts) and parts[idx:idx + 4] in (('\u2c0f', '\u227b', '\u2655', '\u26ef'), ('Artifacts', '\u227b', 'Deliverables', '\u26ef')):
				r = Path(*parts[:idx]).resolve() if 0 < idx else r
				break
		return cls.__unwrap_dual_subdir(r) if r == res else r
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__finalize_delivered_sidecars()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_02_pointer_write_read_atomic_and_turn_key_checked_cleanup_with_launcher()`
	@classmethod
	def clear_if_turn_key(cls, turns_dir: Path | str, conversation_id: str, turn_key: str) -> bool:
		tk = str(turn_key or '').strip()
		deleted = cls.__unlink_if_match(turns_dir, conversation_id, tk) if tk else None
		l_raw = str(deleted.get('launcher_turns_dir') or '').strip() if None is not deleted else ''
		if l_raw and Path(l_raw).resolve() != Path(turns_dir).resolve():
			cls.__unlink_if_match(Path(l_raw), conversation_id, tk)
		return None is not deleted
	# @used-by :meth:`ActiveTurnPointer.__unlink_if_match()`
	# @used-by :meth:`ActiveTurnPointer.read()`
	# @used-by :meth:`ActiveTurnPointer.write()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_02_pointer_write_read_atomic_and_turn_key_checked_cleanup_with_launcher()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_04_dual_repo_handoff_and_scoped_turn_context_cache()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_06_pre_invocation_fast_exit_and_gate_write_primary_and_child_pointers()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
	@classmethod
	def pointer_path(cls, turns_dir: Path | str, conversation_id: str) -> Path:
		safe = _SAFE_ID_RE.sub('_', str(conversation_id or '').strip().lower()).strip('_')
		if not safe or safe in ('.', '..'):
			raise ValueError('ActiveTurnPointer requires a non-empty conversation_id')
		return Path(turns_dir) / f'{safe}{cls.SUFFIX}'
	# @used-by :meth:`ActiveTurnPointer.__follow_fast_handoff()`
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast()`
	# @used-by :meth:`ActiveTurnPointer.__unlink_if_match()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_02_pointer_write_read_atomic_and_turn_key_checked_cleanup_with_launcher()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_05_stale_step_cache_miss_and_overlay_fail_closed_to_lazy_fallback()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_06_pre_invocation_fast_exit_and_gate_write_primary_and_child_pointers()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_08_turn_budget_counter_lazy_trace_event_cache_and_reconciler_cleanup()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
	@classmethod
	def read(cls, turns_dir: Path | str, conversation_id: str) -> dict[str, Any] | None:
		data, norm_cid = (None, str(conversation_id or '').strip().lower())
		with suppress(OSError, ValueError):
			data = json.loads(p.read_text(encoding='utf-8')) if (p := cls.pointer_path(turns_dir, norm_cid)).is_file() and (not cls.__is_link(p)) else None
		return data if isinstance(data, dict) and norm_cid == str(data.get('conversation_id') or '').strip().lower() else None
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.__resolve_state()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_04_dual_repo_handoff_and_scoped_turn_context_cache()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_05_stale_step_cache_miss_and_overlay_fail_closed_to_lazy_fallback()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_13_r3_dual_repo_nested_agents_opt_out_never_unwraps_to_parent()`
	@classmethod
	def resolve_turn_context(cls, payload: Mapping[str, Any] | dict[str, Any], *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(payload, Mapping):
			cid, raw_root, t_path = cls.__extract_payload_context(payload)
			cache = cls.__SCOPED_CONTEXT.get()
			ckey = (cid, str(raw_root or ''), str(t_path or ''), str(payload.get('turnKey') or payload.get('turn_key') or '').strip(), str(Path(backend_override).resolve()) if None is not backend_override else '', id(settings_fn) if None is not settings_fn else 0)
			if None is not cache and ckey in cache:
				r = cache[ckey]
			else:
				hit, fast_val = cls.__resolve_fast(cid, raw_root, t_path, backend_override=backend_override) if cid and None is not raw_root and None is settings_fn else (False, None)
				r = fast_val if hit else cls.__resolve_fallback(payload, raw_root, backend_override=backend_override, settings_fn=settings_fn)
				if None is not cache:
					cache[ckey] = r
		return r
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_04_dual_repo_handoff_and_scoped_turn_context_cache()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_09_r2_preflush_unmatched_step_nested_boundary_worktree_fallback_and_value_cache()`
	@classmethod
	@contextmanager
	def scoped_turn_context(cls) -> Iterator[None]:
		tok = cls.__SCOPED_CONTEXT.set({}) if None is cls.__SCOPED_CONTEXT.get() else None
		try:
			yield
		finally:
			if None is not tok:
				cls.__SCOPED_CONTEXT.reset(tok)
	# @used-by :meth:`ActiveTurnPointer.__cache_fallback_pointers()`
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__sync_handed_off_pointer()`
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__write_active_pointer()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_02_pointer_write_read_atomic_and_turn_key_checked_cleanup_with_launcher()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_03_fast_cache_hit_primary_child_worktree_and_subrepo_zero_heavy_imports()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_04_dual_repo_handoff_and_scoped_turn_context_cache()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_08_turn_budget_counter_lazy_trace_event_cache_and_reconciler_cleanup()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
	# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_13_r3_dual_repo_nested_agents_opt_out_never_unwraps_to_parent()`
	# @used-by :meth:`test_recovery_exemption_policy.RecoveryExemptionPolicyTests.test_04_stall_circuit_gate_uses_active_turn_pointer_with_zero_heavy_or_budget_imports()`
	@classmethod
	def write(cls, turns_dir: Path | str, conversation_id: str, payload: Mapping[str, Any]) -> Path | None:
		norm_cid = str(conversation_id or '').strip().lower()
		doc = {**payload, 'conversation_id': norm_cid, 'schema_version': payload.get('schema_version', 1), 'updated_at': datetime.now(timezone.utc).isoformat()}
		return cls.__atomic_write_json(cls.pointer_path(turns_dir, norm_cid), doc)