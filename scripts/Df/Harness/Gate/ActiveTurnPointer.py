# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
from __future__ import annotations
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager, suppress
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
import json
import os
import re
import sqlite3
_SAFE_ID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
class ActiveTurnPointer:
	SUFFIX = '-active-context.json'
	__SCOPED_CONTEXT: ContextVar[dict[tuple[str, str, str, str, str, int], dict[str, Any] | None] | None] = ContextVar('df_active_turn_pointer_scoped_context', default=None)
	# @used-by :meth:`ActiveTurnPointer.write()`
	@staticmethod
	def __atomic_write_json(path: Path, data: Mapping[str, Any]) -> Path | None:
		r: Path | None = None
		if not HookWorkspaceLocator.is_link(path):
			# 2026-12-31
			# "Route ActiveTurnPointer writes through AtomicWriter":
			# https://github.com/dmitry-ai/harness/issues/1439
			from Df.Harness.Config.AtomicWriter import AtomicWriter
			with suppress(OSError):
				# 2027-01-02
				# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
				# https://github.com/dmitry-ai/harness/issues/1665
				if 'active-turns' == path.parent.name and '♺' == path.parents[1].name and (not HookWorkspaceLocator.is_link(path.parents[1])) and (not HookWorkspaceLocator.is_link(path.parent)) and (not HookWorkspaceLocator.is_link(gi := path.parents[1] / '.gitignore')) and ((not gi.is_file()) or b'*\n' != gi.read_bytes()):
					AtomicWriter(gi, b'*\n').run()
				AtomicWriter(path, (json.dumps(data, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8')).run()
				r = path
		return r
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast()`
	@classmethod
	def __bootstrap_opencode_binding(cls, cid: str, found: tuple[Path, Path], backend_override: Path | None, payload: Mapping[str, Any] | None) -> tuple[bool, dict[str, Any] | None]:
		data_dir, db_p = HookWorkspaceLocator.active_opencode_backend(payload, backend_override)
		r: tuple[bool, dict[str, Any] | None] = (False, None)
		if None is not data_dir and None is not db_p:
			status, real_id, live = HookWorkspaceLocator.oc_session_step(db_p, cid)
			if 'child' == status:
				r = (True, None)
			elif 'primary' == status and None is not live:
				hit = HookWorkspaceLocator.expected_open_state(found[1], data_dir, real_id, live, platform='opencode')
				if None is not hit:
					tid = str(hit[1].get('native_turn_id') or '').strip() or f'oc-{real_id}-{live}'
					binding = cls.__build_binding(found[0], found[1], hit[0], real_id, backend=data_dir, t_path=None, native_start_step=live, handoff_target_root=None, launcher_turns_dir=None, turn_id=tid, rows=[])
					binding['db_path'], binding['log_file'], binding['platform'] = (db_p, None, 'opencode')
					cls.__cache_fallback_pointers(found[1], binding)
					r = (True, binding)
		return r
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast()`
	@classmethod
	def __bootstrap_open_binding(cls, cid: str, found: tuple[Path, Path], t_path: Path | None, backend_override: Path | None) -> tuple[bool, dict[str, Any] | None]:
		active_be = HookWorkspaceLocator.active_backend(t_path, backend_override)
		r: tuple[bool, dict[str, Any] | None] = (False, None)
		if None is not active_be:
			if HookWorkspaceLocator.summary_parent_cid(active_be, cid):
				r = (True, None)
			else:
				live = cls.__latest_user_step(active_be / 'conversations' / f'{cid}.db')
				hit = HookWorkspaceLocator.expected_open_state(found[1], active_be, cid, live) if None is not live else None
				if None is not hit:
					tid = str(hit[1].get('native_turn_id') or '').strip() or f'ag-{cid}-{live}'
					binding = cls.__build_binding(found[0], found[1], hit[0], cid, backend=active_be, t_path=t_path, native_start_step=live, handoff_target_root=None, launcher_turns_dir=None, turn_id=tid, rows=[])
					cls.__cache_fallback_pointers(found[1], binding)
					r = (True, binding)
		return r
	# @used-by :meth:`ActiveTurnPointer.__assemble_primary_binding()`
	# @used-by :meth:`ActiveTurnPointer.__bootstrap_open_binding()`
	# @used-by :meth:`ActiveTurnPointer.__bootstrap_opencode_binding()`
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	# @used-by :meth:`ActiveTurnPointer.__resolve_fallback()`
	@staticmethod
	def __build_binding(canon_root: Path, turns_dir: Path, turn_key: str, session_id: str, *, backend: Path | None, t_path: Path | None, native_start_step: int | None, handoff_target_root: Path | None, launcher_turns_dir: Path | None, turn_id: str | None, rows: list[Mapping[str, Any]]) -> dict[str, Any]:
		return {'backend': backend, 'canon_root': canon_root, 'handoff_target_root': handoff_target_root, 'launcher_turns_dir': launcher_turns_dir, 'log_file': t_path, 'native_start_step': native_start_step, 'rows': rows, 'session_id': session_id, 't_path': t_path, 'turn_id': turn_id, 'turn_key': turn_key, 'turns_dir': turns_dir}
	# @used-by :meth:`ActiveTurnPointer.__bootstrap_open_binding()`
	# @used-by :meth:`ActiveTurnPointer.__bootstrap_opencode_binding()`
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	# @used-by :meth:`ActiveTurnPointer.__resolve_fallback()`
	# @used-by tests/81–100/81.py::T81::t1
	@classmethod
	def __cache_fallback_pointers(cls, orig_turns: Path, binding: dict[str, Any]) -> None:
		turns_dir, cid, tk, ps = (binding['turns_dir'], binding['session_id'], binding['turn_key'], lambda p: str(p.resolve()) if None is not p else None)
		# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
		extra = {'db_path': ps(binding.get('db_path')), 'platform': 'opencode', 'session_id': cid} if 'opencode' == binding.get('platform') else {'platform': str(binding.get('platform') or ('opencode' if cid.startswith('ses_') else 'antigravity'))}
		doc = {**extra, 'backend': ps(binding['backend']), 'canon_root': str(binding['canon_root'].resolve()), 'conversation_id': cid, 'handoff_target_root': ps(binding['handoff_target_root']), 'launcher_turns_dir': ps(binding['launcher_turns_dir']), 'native_start_step': binding['native_start_step'], 'role': 'primary', 'schema_version': 1, 'state_sig': cls.__state_sig(turns_dir / f'{tk}.json'), 't_path': ps(binding['t_path']), 'turn_id': binding['turn_id'], 'turn_key': tk, 'turns_dir': str(turns_dir.resolve())}
		for target_dir in (turns_dir, orig_turns):
			if target_dir.is_dir() and (target_dir is turns_dir or target_dir.resolve() != turns_dir.resolve()):
				cls.write(target_dir, cid, doc)
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	@staticmethod
	def __derive_turn_key(backend: Path | None, sid: str, eff_u: int | None) -> str:
		if None is eff_u:
			r = ''
		elif None is not backend and ((backend / 'conversation_summaries.db').is_file() or (backend / 'conversations' / f'{sid}.db').is_file()):
			from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
			r = dfh_expected_turn_key(backend, sid, eff_u)
		else:
			r = f'{sid}-{eff_u}'
		return r
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`ActiveTurnPointer.__resolve_fallback()`
	@classmethod
	def __fallback_binding(cls, ctx: dict[str, Any], payload: Mapping[str, Any], log_f: Path | None, rows: list[Mapping[str, Any]]) -> dict[str, Any] | None:
		sid, backend = (ctx['session_id'], ctx['backend'])
		db_step = cls.__latest_user_step(ctx['conversations_dir'] / f'{sid}.db') if ctx.get('conversations_dir') else None
		eff_u = max(filter(lambda v: None is not v, (db_step, cls.__last_user_step(rows))), default=None)
		orig_turns, canon_root, turns_dir, matched, h_root, l_turns = cls.__resolve_routed_fallback(ctx, log_f, rows, eff_u)
		matched_key = str((matched or {}).get('key') or '').strip()
		turn_key = matched_key or str(payload.get('turnKey') or payload.get('turn_key') or '').strip() or cls.__derive_turn_key(backend, sid, eff_u)
		r: dict[str, Any] | None = None
		if turn_key:
			turn_id = str((matched or {}).get('native_turn_id') or '').strip() or (None if None is eff_u else f'ag-{sid}-{eff_u}')
			r = cls.__build_binding(canon_root, turns_dir, turn_key, sid, backend=backend, t_path=log_f or ctx['t_path'], native_start_step=eff_u, handoff_target_root=h_root, launcher_turns_dir=l_turns, turn_id=turn_id, rows=rows)
			# 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699
			if matched_key and (matched or {}).get('status') not in ('abandoned', 'delivered'):
				cls.__cache_fallback_pointers(orig_turns, r)
		return r
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast_handoff()`
	@classmethod
	def __follow_fast_handoff(cls, ptr: Mapping[str, Any], cid: str, turns_dir: Path, step: int | None, tk: str, h_raw: str, launcher: Path | None) -> tuple[Path, Path, str, Path | None, Path | None] | None:
		r: tuple[Path, Path, str, Path | None, Path | None] | None = None
		t_found = HookWorkspaceLocator.fast_turns_dir(Path(h_raw).resolve())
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
	def __is_fresh_primary(cls, ptr: Mapping[str, Any], cid: str, backend: Path | None, active_backend: Path | None, *, oc_db: Path | None=None) -> tuple[bool, int | None]:
		step = ptr.get('native_start_step') if isinstance(ptr.get('native_start_step'), int) and (not isinstance(ptr.get('native_start_step'), bool)) else None
		ptr_be = Path(str(ptr['backend']).strip()).resolve() if str(ptr.get('backend') or '').strip() else None
		be_ok = None is not backend and (None is active_backend or None is ptr_be or active_backend == ptr_be)
		if 'opencode' == ptr.get('platform') or cid.startswith('ses_'):
			db_p = oc_db or (Path(str(ptr['db_path']).strip()).resolve() if str(ptr.get('db_path') or '').strip() else None)
			st, _, live = HookWorkspaceLocator.oc_session_step(db_p, cid) if be_ok and None is not step else ('unavailable', '', None)
			r = ('primary' == st and None is not live and live == step, step)
		else:
			live = cls.__latest_user_step(backend / 'conversations' / f'{cid}.db') if be_ok and None is not step else None
			r = (None is not live and live == step, step)
		return r
	# @used-by :meth:`ActiveTurnPointer.__fallback_binding()`
	@staticmethod
	def __last_user_step(rows: list[Mapping[str, Any]]) -> int | None:
		steps = [row.get('step_index') if isinstance(row.get('step_index'), int) and (not isinstance(row.get('step_index'), bool)) else idx for idx, row in enumerate(rows) if isinstance(row, Mapping) and 'USER_INPUT' == row.get('type')]
		return steps[-1] if steps else None
	# @used-by :meth:`ActiveTurnPointer.__bootstrap_open_binding()`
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
	# @used-by :meth:`ActiveTurnPointer.__primary_binding()`
	@classmethod
	def __assemble_primary_binding(cls, ptr: Mapping[str, Any], cid: str, resolved: tuple[Path, Path, str, Path | None, Path | None], step: int | None, backend: Path | None, t_path: Path | None, is_oc: bool, oc_db: Path | None) -> dict[str, Any]:
		eff_canon, eff_turns, eff_tk, eff_handoff, eff_launcher = resolved
		ptr_tp = str(ptr.get('t_path') or '').strip()
		eff_cid = str(ptr.get('session_id') or ptr.get('conversation_id') or cid).strip() or cid
		pref = 'oc' if is_oc else 'ag'
		turn_id = str(ptr.get('turn_id') or '').strip() or (None if None is step else f'{pref}-{eff_cid}-{step}')
		binding = cls.__build_binding(eff_canon, eff_turns, eff_tk, eff_cid, backend=backend, t_path=t_path or (Path(ptr_tp).resolve() if ptr_tp else None), native_start_step=step, handoff_target_root=eff_handoff, launcher_turns_dir=eff_launcher, turn_id=turn_id, rows=[])
		if is_oc:
			eff_db = oc_db or (Path(str(ptr['db_path']).strip()).resolve() if str(ptr.get('db_path') or '').strip() else None)
			binding['db_path'], binding['log_file'], binding['platform'] = (eff_db, None, 'opencode')
		return binding
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast()`
	@classmethod
	def __primary_binding(cls, ptr: Mapping[str, Any], cid: str, found: tuple[Path, Path], t_path: Path | None, backend_override: Path | None, *, payload: Mapping[str, Any] | None=None) -> tuple[bool, dict[str, Any] | None]:
		is_oc = 'opencode' == ptr.get('platform') or cid.startswith('ses_')
		oc_be, oc_db = HookWorkspaceLocator.active_opencode_backend(payload, backend_override) if is_oc else (None, None)
		active_be = oc_be if is_oc else HookWorkspaceLocator.active_backend(t_path, backend_override)
		ptr_be = str(ptr.get('backend') or '').strip()
		backend = active_be or (Path(ptr_be).resolve() if ptr_be else None)
		fresh, step = cls.__is_fresh_primary(ptr, cid, backend, active_be, oc_db=oc_db)
		resolved = cls.__resolve_fast_handoff(ptr, cid, found[0], found[1], step) if fresh else None
		return (False, None) if None is resolved else (True, cls.__assemble_primary_binding(ptr, cid, resolved, step, backend, t_path, is_oc, oc_db))
	# @used-by :meth:`ActiveTurnPointer.resolve_turn_context()`
	@classmethod
	def __resolve_fallback(cls, payload: Mapping[str, Any], raw_root: Path | None, *, backend_override: Path | None, settings_fn: Any) -> dict[str, Any] | None:
		from Df.Harness.Hook.TraceEventCache import TraceEventCache
		from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
		unwrapped = HookWorkspaceLocator.unwrap_project_root(raw_root) if None is not raw_root else None
		eff_pay = {**payload, 'cwd': str(unwrapped)} if None is not unwrapped and unwrapped != raw_root else dict(payload)
		ctx = WorkspaceContextFacade.resolve_hook_context(eff_pay, backend_override=backend_override, settings_fn=settings_fn, allow_transcript_fast_paths=True, allow_opencode=True)
		r: dict[str, Any] | None = None
		if None is not ctx:
			if 'opencode' == ctx.get('platform'):
				from Df.Harness.lib.hook_opencode_pretool_ops import dfh_oc_fallback_turn_binding
				r = dfh_oc_fallback_turn_binding(ctx, payload, cls.__cache_fallback_pointers, cls.__build_binding)
			else:
				logs = ctx['brain_dir'] / ctx['session_id'] / '.system_generated/logs'
				log_f = ctx['t_path'] if None is not ctx['t_path'] and ctx['t_path'].is_file() else next(filter(Path.is_file, (logs / 'transcript_full.jsonl', logs / 'transcript.jsonl')), None)
				r = cls.__fallback_binding(ctx, payload, log_f, TraceEventCache(log_f, cwd=ctx['canon_root']).run() if None is not log_f else [])
		return r
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`ActiveTurnPointer.resolve_turn_context()`
	@classmethod
	def __resolve_fast(cls, cid: str, raw_root: Path, t_path: Path | None, *, backend_override: Path | None, payload: Mapping[str, Any] | None=None) -> tuple[bool, dict[str, Any] | None]:
		found = HookWorkspaceLocator.fast_turns_dir(raw_root)
		ptr = cls.read(found[1], cid) if None is not found else None
		role = str(ptr.get('role') or '').strip().lower() if None is not ptr else ''
		if 'child' == role:
			r: tuple[bool, dict[str, Any] | None] = (True, None)
		elif 'primary' == role and None is not found and None is not ptr:
			r = cls.__primary_binding(ptr, cid, found, t_path, backend_override, payload=payload)
		elif None is ptr and None is not found:
			r = cls.__bootstrap_opencode_binding(cid, found, backend_override, payload) if cid.startswith('ses_') else cls.__bootstrap_open_binding(cid, found, t_path, backend_override)
		else:
			r = (False, None)
		return r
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
				# 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699
				r = isinstance(st, dict) and st.get('status') not in (('abandoned', 'delivered', 'handed_off') if require_unhanded else ('abandoned', 'delivered'))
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
				# 2027-01-02
				# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
				# https://github.com/dmitry-ai/harness/issues/1665
				p = cls.pointer_path(turns_dir, conversation_id)
				for fp in ((p, Path(turns_dir) / f'{p.stem}{cls.SUFFIX}') if p.parent != Path(turns_dir) else (p,)):
					fp.unlink(missing_ok=True)
				r = ptr
		return r
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__finalize_delivered_sidecars()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.on_turn_abandoned()`
	# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__complete_delivered()`
	# @used-by tests/141–160/156.py::T156::t3
	# @used-by tests/241–260/255.py::T255::t1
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
	# @used-by tests/201–220/203.py::T203::t8
	# @used-by tests/241–260/255.py::T255::t1
	# @used-by tests/241–260/255.py::T255::t3
	@classmethod
	def pointer_path(cls, turns_dir: Path | str, conversation_id: str) -> Path:
		safe = _SAFE_ID_RE.sub('_', str(conversation_id or '').strip().lower()).strip('_')
		if not safe or safe in ('.', '..'):
			raise ValueError('ActiveTurnPointer requires a non-empty conversation_id')
		# 2027-01-02
		# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
		# https://github.com/dmitry-ai/harness/issues/1665
		td = Path(turns_dir)
		return (td.parents[2] / '♺/active-turns' / f'{safe}.json') if 4 <= len(td.parents) and ('ꘖ', 'Ⰿ'.casefold(), '♕', 'turns') == tuple((p.casefold() for p in td.parts[-4:])) and HookWorkspaceLocator.is_v3_root(td.parents[3]) else (td / f'{safe}{cls.SUFFIX}')
	# @used-by :meth:`ActiveTurnPointer.__follow_fast_handoff()`
	# @used-by :meth:`ActiveTurnPointer.__resolve_fast()`
	# @used-by :meth:`ActiveTurnPointer.__unlink_if_match()`
	# @used-by :meth:`ActiveTurnPointer.write()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.__follow_handoff()`
	# @used-by :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.resolve_turn_key()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__probe_turns_pointer()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__follow_pointer_handoff()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__scratch_target_allowed()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__read_existing_pointer()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.sync_handoff_pointer()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyCompletionSpecification.EmergencyCompletionSpecification.matching_record()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__is_non_primary()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideCli.EmergencyOverrideCli.__latest_step_from_pointer()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.__handoff_turns_dir()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.is_child_or_reviewer_payload()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.is_analytical_state()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.matching_record()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__is_active_open_turn()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__is_non_primary()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideCli.FreestyleOverrideCli.__latest_step_from_pointer()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__classify_with_emergency()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__follow_handoff()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__load_pointer_turn_state()`
	# @used-by :meth:`Df.Harness.Gate.SelfRepairContextSpecification.SelfRepairContextSpecification.__resolve_pointer_turn()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__resolve_turns_dir_key()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__find_active_pointer()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__follow_handoff_ptr()`
	# @used-by :meth:`Df.Harness.Issue.IssueScopeContextResolver.IssueScopeContextResolver.__follow_handoff()`
	# @used-by :meth:`Df.Harness.Issue.IssueScopeContextResolver.IssueScopeContextResolver.__resolve_child_target()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.__sync_preset_single()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.__sync_single()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.__walk_lineage()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.resolve_analytical_owner()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.resolve_freestyle_owner()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.resolve_handoff_turns_dir()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.resolve_issue_parent_cid()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__follow_pointer()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__active_cid_turn_file()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__unscoped_dir_receipts()`
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/101–120/103.py::T103::t2
	# @used-by tests/101–120/103.py::T103::t9
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/151.py::T151::t1
	# @used-by tests/141–160/155.py::T155::t1
	# @used-by tests/241–260/255.py::T255::t1
	# @used-by tests/241–260/258.py::T258::t3
	# @used-by tests/241–260/259.py::T259::t1
	# @used-by tests/81–100/81.py
	# @used-by tests/81–100/81.py::T81::t1
	# @used-by tests/81–100/81.py::T81::t4
	# @used-by tests/81–100/81.py::T81::t5
	# @used-by tests/81–100/81.py::T81::t6
	@classmethod
	def read(cls, turns_dir: Path | str, conversation_id: str) -> dict[str, Any] | None:
		data, norm_cid = (None, str(conversation_id or '').strip().lower())
		with suppress(OSError, ValueError):
			# 2027-01-02
			# "Route fast-path runtime locators and local caches to V3 contours (Slice S2)":
			# https://github.com/dmitry-ai/harness/issues/1665
			cand = p if (p := cls.pointer_path(turns_dir, norm_cid)).is_file() or p.parent == Path(turns_dir) else (Path(turns_dir) / f'{p.stem}{cls.SUFFIX}')
			data = json.loads(cand.read_text(encoding='utf-8')) if cand.is_file() and (not HookWorkspaceLocator.is_link(cand)) else None
		return data if isinstance(data, dict) and norm_cid == str(data.get('conversation_id') or '').strip().lower() else None
	# @used-by :meth:`Df.Harness.Gate.AsyncPollingPreToolGate.AsyncPollingPreToolGate.__resolve_scope()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.resolve_pre_tool_turn_binding()`
	# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__parent_binding()`
	# @used-by :meth:`Df.Harness.Gate.RepoTouchLedger.RepoTouchLedger.__resolve_binding()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.__lookup_parent_binding()`
	# @used-by :meth:`Df.Harness.Gate.RuleReadWindowStore.RuleReadWindowStore.resolve_actor_binding()`
	# @used-by :meth:`Df.Harness.Gate.StallCircuitGate.StallCircuitGate.__resolve_state()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__find_parent_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__resolve_telemetry_binding()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_step_telemetry()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__parent_binding()`
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__resolve_binding()`
	# @used-by :meth:`Df.Harness.Hook.AdvisoryBus.AdvisoryBus.publish_item_for_payload()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__parent_bind()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__resolve_binding()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetTurnScope.RatchetTurnScope.__payload_identity()`
	# @used-by :meth:`Df.Harness.Tdd.WriteClassificationReceipt.WriteClassificationReceipt.__resolve_antigravity_parent()`
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	# @used-by tests/61–80/68.py
	@classmethod
	def resolve_turn_context(cls, payload: Mapping[str, Any] | dict[str, Any], *, backend_override: Path | None=None, settings_fn: Any=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(payload, Mapping):
			cid, raw_root, t_path = HookWorkspaceLocator.extract_payload_context(payload)
			cache = cls.__SCOPED_CONTEXT.get()
			ckey = (cid, str(raw_root or ''), f"{t_path or payload.get('dbPath') or ''}|{str(payload.get('platform') or '').strip().lower()}|{str(payload.get('instance') or '').strip()}", str(payload.get('turnKey') or payload.get('turn_key') or '').strip(), str(Path(backend_override).resolve()) if None is not backend_override else '', id(settings_fn) if None is not settings_fn else 0)
			if None is not cache and ckey in cache:
				r = cache[ckey]
			else:
				hit, fast_val = cls.__resolve_fast(cid, raw_root, t_path, backend_override=backend_override, payload=payload) if cid and None is not raw_root and None is settings_fn else (False, None)
				r = fast_val if hit else cls.__resolve_fallback(payload, raw_root, backend_override=backend_override, settings_fn=settings_fn)
				if None is not cache:
					cache[ckey] = r
		return r
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.run()`
	# @used-by :meth:`Df.Harness.Hook.RulesServerGate.RulesServerGate.__run_strict()`
	# @used-by tests/101–120/109.py::T109::t10
	# @used-by tests/101–120/109.py::T109::t5
	# @used-by tests/101–120/109.py::T109::t6
	# @used-by tests/101–120/111.py::T111::t1
	# @used-by tests/61–80/68.py::T68::t1
	# @used-by tests/61–80/68.py::T68::t10
	# @used-by tests/61–80/68.py::T68::t12
	# @used-by tests/61–80/68.py::T68::t13
	# @used-by tests/61–80/68.py::T68::t2
	# @used-by tests/61–80/68.py::T68::t3
	# @used-by tests/61–80/68.py::T68::t4
	# @used-by tests/61–80/68.py::T68::t6
	# @used-by tests/61–80/68.py::T68::t7
	# @used-by tests/61–80/68.py::T68::t8
	# @used-by tests/61–80/68.py::T68::t9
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
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.sync_active_pointer()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.sync_handoff_pointer()`
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__sync_handed_off_pointer()`
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__write_active_pointer()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.__sync_preset_single()`
	# @used-by :meth:`Df.Harness.Policy.ActivePolicyProjection.ActivePolicyProjection.__sync_single()`
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/101–120/103.py::T103::t11
	# @used-by tests/101–120/103.py::T103::t12
	# @used-by tests/101–120/103.py::T103::t2
	# @used-by tests/101–120/103.py::T103::t4
	# @used-by tests/101–120/103.py::T103::t7
	# @used-by tests/101–120/112.py::T112::t2
	# @used-by tests/101–120/112.py::T112::t3
	# @used-by tests/101–120/112.py::T112::t6
	# @used-by tests/101–120/112.py::T112::t7
	# @used-by tests/101–120/117.py::T117::_seed_fw
	# @used-by tests/141–160/145.py::T145::t10
	# @used-by tests/141–160/145.py::T145::t11
	# @used-by tests/141–160/145.py::T145::t12
	# @used-by tests/141–160/145.py::T145::t13
	# @used-by tests/141–160/145.py::T145::t14
	# @used-by tests/141–160/145.py::T145::t3
	# @used-by tests/141–160/145.py::T145::t4
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/145.py::T145::t7
	# @used-by tests/141–160/145.py::T145::t8
	# @used-by tests/141–160/145.py::T145::t9
	# @used-by tests/141–160/151.py
	# @used-by tests/141–160/151.py::T151::t1
	# @used-by tests/141–160/151.py::T151::t5
	# @used-by tests/141–160/151.py::T151::t7
	# @used-by tests/141–160/152.py::T152::t3
	# @used-by tests/141–160/152.py::T152::t7
	# @used-by tests/141–160/154.py::T154::_seed_proj
	# @used-by tests/141–160/154.py::T154::t10
	# @used-by tests/141–160/154.py::T154::t14
	# @used-by tests/141–160/154.py::T154::t15
	# @used-by tests/141–160/154.py::T154::t16
	# @used-by tests/141–160/154.py::T154::t17
	# @used-by tests/141–160/154.py::T154::t2
	# @used-by tests/141–160/154.py::T154::t3
	# @used-by tests/141–160/154.py::T154::t5
	# @used-by tests/141–160/154.py::T154::t8
	# @used-by tests/141–160/155.py::T155::t1
	# @used-by tests/141–160/156.py::T156::t3
	# @used-by tests/181–200/190.py::T190::t2
	# @used-by tests/181–200/190.py::T190::t4
	# @used-by tests/181–200/197.py::T197::t7
	# @used-by tests/201–220/206.py::T206::_seed
	# @used-by tests/201–220/206.py::T206::t2
	# @used-by tests/21–40/36.py::T36::t10
	# @used-by tests/241–260/255.py::T255::t1
	# @used-by tests/241–260/255.py::T255::t3
	# @used-by tests/241–260/257.py::T257::t5
	# @used-by tests/241–260/258.py::T258::t3
	# @used-by tests/241–260/259.py::T259::t1
	# @used-by tests/241–260/259.py::T259::t5
	# @used-by tests/41–60/42.py::T42::_seed_meta_ref_turn
	# @used-by tests/41–60/42.py::T42::t4
	# @used-by tests/41–60/42.py::T42::t5
	# @used-by tests/41–60/42.py::T42::t6
	# @used-by tests/41–60/55.py::T55::_seed_handoff
	# @used-by tests/41–60/55.py::T55::_seed_workspace
	# @used-by tests/41–60/56.py::T56::t11
	# @used-by tests/41–60/56.py::T56::t13
	# @used-by tests/41–60/56.py::T56::t14
	# @used-by tests/41–60/56.py::T56::t15
	# @used-by tests/61–80/77.py::T77::t4
	# @used-by tests/81–100/81.py::T81::t3
	@classmethod
	def write(cls, turns_dir: Path | str, conversation_id: str, payload: Mapping[str, Any]) -> Path | None:
		raw_cid = str(conversation_id or '').strip()
		norm_cid = raw_cid.lower()
		stored_cid = raw_cid if raw_cid.startswith('ses_') else norm_cid
		# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
		prev = None if 'aspect_policy_digest' in payload else cls.read(turns_dir, norm_cid)
		kept = {'aspect_policy_digest': prev['aspect_policy_digest']} if isinstance(prev, dict) and payload.get('turn_key') and prev.get('turn_key') == payload.get('turn_key') and None is not payload.get('state_sig') and prev.get('state_sig') == payload.get('state_sig') and isinstance(prev.get('aspect_policy_digest'), dict) else {}
		doc = {**kept, **payload, 'conversation_id': stored_cid, 'schema_version': payload.get('schema_version', 1), 'updated_at': datetime.now(timezone.utc).isoformat()}
		return cls.__atomic_write_json(cls.pointer_path(turns_dir, norm_cid), doc)