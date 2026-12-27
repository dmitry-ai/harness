# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
from __future__ import annotations
from collections.abc import Sequence
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import re
_SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
class TurnTelemetryRepository:
	# @used-by :meth:`TurnTelemetryRepository.sync_active_pointer()`
	# @used-by :meth:`TurnTelemetryRepository.sync_handoff_pointer()`
	@classmethod
	def __build_pointer_doc(cls, t_root: Path, t_turns: Path, tk: str, cid: str, prev: dict[str, Any], *, native_start_step: int | None, backend: Path | None, handoff_target_root: Path | None, launcher_turns_dir: Path | None, turn_id: str | None, t_path: Path | None) -> dict[str, Any]:
		be_str = str(Path(backend).resolve()) if None is not backend else (str(prev.get('backend') or '').strip() or None)
		tp_str = str(Path(t_path).resolve()) if None is not t_path else (str(prev.get('t_path') or '').strip() or None)
		# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
		plat = cls.__resolve_pointer_platform(prev, cid, turn_id or prev.get('turn_id'), (be_str, tp_str, t_turns / f'{tk}.json'))
		pref = 'oc' if 'opencode' == plat else 'ag'
		eff_tid = turn_id or (f'{pref}-{cid}-{native_start_step}' if None is not native_start_step else prev.get('turn_id'))
		h_str = str(Path(handoff_target_root).resolve()) if None is not handoff_target_root else None
		l_str = str(Path(launcher_turns_dir).resolve()) if None is not launcher_turns_dir else None
		extra = {'platform': plat} if plat else {}
		return {**extra, 'backend': be_str, 'canon_root': str(t_root), 'conversation_id': cid, 'handoff_target_root': h_str, 'launcher_turns_dir': l_str, 'native_start_step': native_start_step, 'role': 'primary', 'schema_version': 1, 'state_sig': cls.__state_sig(t_turns / f'{tk}.json'), 't_path': tp_str, 'turn_id': eff_tid, 'turn_key': tk, 'turns_dir': str(t_turns)}
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`TurnTelemetryRepository.__build_pointer_doc()`
	@staticmethod
	def __resolve_pointer_platform(prev: dict[str, Any], cid: str, turn_id: Any, paths: tuple[str | None, str | None, Path]) -> str:
		raw = str(prev.get('platform') or '').strip().lower()
		tid = str(turn_id or '').strip().lower()
		be_norm = f"/{str(paths[0] or '').replace(chr(92), '/').lower()} /{str(paths[1] or '').replace(chr(92), '/').lower()}"
		if raw:
			r = raw
		elif cid.startswith('ses_') or tid.startswith('oc-') or prev.get('db_path'):
			r = 'opencode'
		elif tid.startswith('ag-') or '/.gemini/antigravity' in be_norm:
			r = 'antigravity'
		elif tid.startswith('cx-') or '/.codex' in be_norm:
			r = 'codex'
		else:
			r = TurnTelemetryRepository.__state_platform(paths[2])
		return r
	# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
	# @used-by :meth:`TurnTelemetryRepository.__resolve_pointer_platform()`
	@staticmethod
	def __state_platform(state_p: Path) -> str:
		r = ''
		if state_p.is_file() and (not HookWorkspaceLocator.is_link(state_p)):
			with suppress(OSError, ValueError):
				st = json.loads(state_p.read_text(encoding='utf-8'))
				if isinstance(st, dict):
					r = str(st.get('platform') or '').strip().lower()
		return r
	# @used-by :meth:`TurnTelemetryRepository.__collect_source_snapshots()`
	@classmethod
	def __collect_candidate_paths(cls, t_root: Path, target_turns: Path, target_budget: Path, cid: str, source_turns_dirs: Sequence[Path], source_turn_keys: Sequence[str], native_start_step: int | None) -> list[Path]:
		src_dirs = list(dict.fromkeys((Path(d).resolve() for d in source_turns_dirs if None is not d and Path(d).is_dir())))
		keys = list(dict.fromkeys((k for k in (str(x or '').strip() for x in source_turn_keys) if k)))
		if None is not native_start_step:
			keys.append(f'{cid}-{native_start_step}')
		keys.extend(cls.__discover_handed_off_keys(src_dirs, t_root, cid, native_start_step))
		out: list[Path] = []
		seen = {target_budget.resolve()}
		for d in (*src_dirs, target_turns):
			for key in keys:
				cand = d / f'{cls.__safe_key(key)}-budget.json'
				if cand.is_file() and (not HookWorkspaceLocator.is_link(cand)) and (res := cand.resolve()) not in seen:
					seen.add(res)
					out.append(res)
		return out
	# @used-by :meth:`TurnTelemetryRepository.consolidate_handoff_telemetry()`
	@classmethod
	def __collect_source_snapshots(cls, t_root: Path, target_turns: Path, target_budget: Path, cid: str, source_turns_dirs: Sequence[Path], source_turn_keys: Sequence[str], native_start_step: int | None) -> list[tuple[str, dict[str, Any]]]:
		out: list[tuple[str, dict[str, Any]]] = []
		for cand in cls.__collect_candidate_paths(t_root, target_turns, target_budget, cid, source_turns_dirs, source_turn_keys, native_start_step):
			snap = cls.__read_budget_snapshot(cand, cid)
			if None is not snap:
				out.append((cand.as_posix().lower(), snap))
		return out
	# @used-by :meth:`TurnTelemetryRepository.__collect_candidate_paths()`
	@classmethod
	def __discover_handed_off_keys(cls, src_dirs: Sequence[Path], t_root: Path, cid: str, native_start_step: int | None) -> list[str]:
		found: list[str] = []
		t_norm = t_root.resolve().as_posix().lower()
		for d in src_dirs:
			for bf in sorted(d.glob('*-budget.json')):
				tk = bf.name[:-12]
				if tk and cls.__is_matching_launcher_turn(d / f'{tk}.json', t_norm, cid, native_start_step):
					found.append(tk)
		return found
	# @used-by :meth:`TurnTelemetryRepository.__discover_handed_off_keys()`
	@staticmethod
	def __is_matching_launcher_turn(state_p: Path, target_norm: str, cid: str, native_start_step: int | None) -> bool:
		r = False
		if state_p.is_file() and (not HookWorkspaceLocator.is_link(state_p)):
			with suppress(OSError, ValueError):
				st = json.loads(state_p.read_text(encoding='utf-8'))
				if isinstance(st, dict) and 'handed_off' == st.get('status') and cid == str(st.get('conversation_id') or '').strip().lower():
					dest = st.get('handed_off_to') if isinstance(st.get('handed_off_to'), dict) else {}
					d_raw = str(dest.get('project_root') or '').strip()
					step_ok = None is native_start_step or native_start_step == st.get('native_start_step')
					r = bool(d_raw) and Path(d_raw).resolve().as_posix().lower() == target_norm and step_ok
		return r
	# @used-by :meth:`TurnTelemetryRepository.consolidate_handoff_telemetry()`
	@classmethod
	def __merge_into_target(cls, target_turns: Path, target_tk: str, cid: str, snapshots: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
		safe = cls.__safe_key(target_tk)
		budget_p, lock_p = (target_turns / f'{safe}-budget.json', target_turns / f'{safe}-budget.lock')
		payload: dict[str, Any] = {}
		try:
			with dfh_locked(lock_p):
				payload = cls.__read_budget_snapshot(budget_p, cid, expected_key=target_tk) or {}
				payload['conversation_id'] = cid
				payload['turn_key'] = target_tk
				watermarks = dict(payload.get('consolidated_sources')) if isinstance(payload.get('consolidated_sources'), dict) else {}
				changed = False
				for src_id, snap in snapshots:
					changed = cls.__merge_one_snapshot(payload, watermarks, src_id, snap) or changed
				if changed:
					payload['consolidated_sources'] = watermarks
					payload['updated_at'] = datetime.now(timezone.utc).isoformat()
					dfh_replace_bytes(budget_p, (json.dumps(payload, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
		except OSError:
			pass
		return payload
	# @used-by :meth:`TurnTelemetryRepository.__merge_into_target()`
	@classmethod
	def __merge_one_snapshot(cls, payload: dict[str, Any], watermarks: dict[str, Any], src_id: str, snap: dict[str, Any]) -> bool:
		prev = watermarks.get(src_id) if isinstance(watermarks.get(src_id), dict) else {}
		next_wm = dict(prev)
		changed = False
		for field in ('tool_step_count', 'production_write_count', 'tracked_code_write_count'):
			src_val, prev_val = (cls.__nonneg_int(snap.get(field)), cls.__nonneg_int(prev.get(field)))
			if src_val > prev_val:
				payload[field] = cls.__nonneg_int(payload.get(field)) + (src_val - prev_val)
				next_wm[field] = src_val
				changed = True
		changed = cls.__merge_touched_files(payload, snap) or changed
		if changed:
			watermarks[src_id] = next_wm
		return changed
	# @used-by :meth:`TurnTelemetryRepository.__merge_one_snapshot()`
	@staticmethod
	def __merge_touched_files(payload: dict[str, Any], snap: dict[str, Any]) -> bool:
		touched = [str(p) for p in (payload.get('production_touched_files') or ()) if isinstance(p, str)]
		changed = False
		for raw in snap.get('production_touched_files') or ():
			if isinstance(raw, str) and raw and raw not in touched:
				touched.append(raw)
				changed = True
		if touched:
			payload['production_touched_files'] = touched
		return changed
	# @used-by :meth:`TurnTelemetryRepository.__merge_one_snapshot()`
	@staticmethod
	def __nonneg_int(val: Any) -> int:
		return val if isinstance(val, int) and (not isinstance(val, bool)) and 0 <= val else 0
	# @used-by :meth:`TurnTelemetryRepository.__collect_source_snapshots()`
	# @used-by :meth:`TurnTelemetryRepository.__merge_into_target()`
	@staticmethod
	def __read_budget_snapshot(path: Path, cid: str, *, expected_key: str | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file() and (not HookWorkspaceLocator.is_link(path)):
			with suppress(OSError, ValueError):
				data = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(data, dict):
					d_cid, d_key = (str(data.get('conversation_id') or '').strip().lower(), str(data.get('turn_key') or '').strip())
					if ((not d_cid) or d_cid == cid) and (None is expected_key or d_key == expected_key):
						r = dict(data)
		return r
	# @used-by :meth:`TurnTelemetryRepository.consolidate_handoff_telemetry()`
	# @used-by :meth:`TurnTelemetryRepository.sync_active_pointer()`
	@staticmethod
	def __read_existing_pointer(t_turns: Path, l_turns: Path | None, cid: str) -> dict[str, Any]:
		t_prev = ActiveTurnPointer.read(t_turns, cid) if t_turns.is_dir() else None
		l_prev = ActiveTurnPointer.read(l_turns, cid) if None is t_prev and None is not l_turns and l_turns.is_dir() else None
		return t_prev or l_prev or {}
	# @used-by :meth:`TurnTelemetryRepository.__collect_candidate_paths()`
	# @used-by :meth:`TurnTelemetryRepository.__merge_into_target()`
	# @used-by :meth:`TurnTelemetryRepository.consolidate_handoff_telemetry()`
	@staticmethod
	def __safe_key(raw: str) -> str:
		return _SAFE_KEY_RE.sub('_', str(raw or '').strip()).strip('_') or 'turn'
	# @used-by :meth:`TurnTelemetryRepository.__build_pointer_doc()`
	@staticmethod
	def __state_sig(path: Path) -> list[int] | None:
		r: list[int] | None = None
		with suppress(OSError):
			st = path.stat()
			r = [st.st_mtime_ns, st.st_size]
		return r
	# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
	# @used-by :meth:`TurnTelemetryRepository.sync_begin_telemetry()`
	@classmethod
	def consolidate_handoff_telemetry(cls, target_root: Path, target_turns_dir: Path, target_turn_key: str, conversation_id: str, *, source_turns_dirs: Sequence[Path]=(), source_turn_keys: Sequence[str]=(), native_start_step: int | None=None, backend: Path | None=None, launcher_turns_dir: Path | None=None, turn_id: str | None=None, t_path: Path | None=None) -> dict[str, Any]:
		cid, tk = (str(conversation_id or '').strip().lower(), str(target_turn_key or '').strip())
		t_root, t_turns = (Path(target_root).resolve(), Path(target_turns_dir).resolve())
		result: dict[str, Any] = {}
		if cid and tk and t_turns.is_dir():
			budget_p = t_turns / f'{cls.__safe_key(tk)}-budget.json'
			snaps = cls.__collect_source_snapshots(t_root, t_turns, budget_p, cid, source_turns_dirs, source_turn_keys, native_start_step)
			if snaps:
				result = cls.__merge_into_target(t_turns, tk, cid, snaps)
			if None is not launcher_turns_dir or cls.__read_existing_pointer(t_turns, None, cid):
				handoff_root = t_root if None is not launcher_turns_dir and Path(launcher_turns_dir).resolve() != t_turns else None
				cls.sync_active_pointer(t_root, t_turns, tk, cid, native_start_step=native_start_step, backend=backend, handoff_target_root=handoff_root, launcher_turns_dir=launcher_turns_dir, turn_id=turn_id, t_path=t_path)
		return result
	# @used-by :meth:`TurnTelemetryRepository.consolidate_handoff_telemetry()`
	# @used-by tests/81–100/81.py::T81::t1
	# @used-by tests/81–100/81.py::T81::t4
	# @used-by tests/81–100/82.py
	# @used-by tests/81–100/82.py::T82::t1
	@classmethod
	def sync_active_pointer(cls, target_root: Path, target_turns_dir: Path, target_turn_key: str, conversation_id: str, *, native_start_step: int | None=None, backend: Path | None=None, handoff_target_root: Path | None=None, launcher_turns_dir: Path | None=None, turn_id: str | None=None, t_path: Path | None=None) -> Path | None:
		cid, tk = (str(conversation_id or '').strip().lower(), str(target_turn_key or '').strip())
		r: Path | None = None
		if cid and tk:
			t_root, t_turns = (Path(target_root).resolve(), Path(target_turns_dir).resolve())
			l_turns = Path(launcher_turns_dir).resolve() if None is not launcher_turns_dir else None
			prev = cls.__read_existing_pointer(t_turns, l_turns, cid)
			doc = cls.__build_pointer_doc(t_root, t_turns, tk, cid, prev, native_start_step=native_start_step, backend=backend, handoff_target_root=handoff_target_root, launcher_turns_dir=l_turns, turn_id=turn_id, t_path=t_path)
			if t_turns.is_dir():
				r = ActiveTurnPointer.write(t_turns, cid, doc)
			if None is not l_turns and l_turns.is_dir() and l_turns != t_turns:
				wrote_l = ActiveTurnPointer.write(l_turns, cid, doc)
				r = r if None is not r else wrote_l
		return r
	# 2026-12-09 "Implement TurnTelemetryRepository and four-state Antigravity stale reservation pruning": https://github.com/dmitry-ai/harness/issues/641
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.finalize_begin_locked()`
	@classmethod
	def sync_begin_telemetry(cls, root: Path, native: dict[str, Any], turn: dict[str, Any], value: dict[str, Any], launcher_handoff: Sequence[dict[str, Any]], folder_fn: Any) -> dict[str, Any]:
		from Df.Harness.lib.path_resolve import dfh_same_project_root
		ws_origin = native.get('workspace_root')
		l_roots = [Path(h['launcher_root']) for h in launcher_handoff if h.get('launcher_root')]
		if ws_origin and (not dfh_same_project_root(ws_origin, root)):
			l_roots.append(Path(ws_origin))
		src_dirs = [folder_fn(r) for r in l_roots]
		src_keys = [str(h['turn_key']) for h in launcher_handoff if h.get('turn_key')]
		be_raw = str(native.get('native_backend') or '').strip()
		return cls.consolidate_handoff_telemetry(root, folder_fn(root), value['key'], str(native.get('conversation_id') or ''), source_turns_dirs=src_dirs, source_turn_keys=src_keys, native_start_step=turn.get('start_step'), backend=Path(be_raw) if be_raw else None, launcher_turns_dir=src_dirs[0] if src_dirs else None, turn_id=value.get('native_turn_id'))
	# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
	# @used-by tests/81–100/81.py::T81::t1
	@classmethod
	def sync_handoff_pointer(cls, launcher_turns_dir: Path, target_root: Path, target_turns_dir: Path, conversation_id: str, turn_key: str, *, native_start_step: int | None=None, backend: Path | None=None, turn_id: str | None=None, t_path: Path | None=None) -> Path | None:
		cid, tk = (str(conversation_id or '').strip().lower(), str(turn_key or '').strip())
		l_turns, t_root, t_turns = (Path(launcher_turns_dir).resolve(), Path(target_root).resolve(), Path(target_turns_dir).resolve())
		r: Path | None = None
		if cid and tk and l_turns.is_dir():
			prev = ActiveTurnPointer.read(l_turns, cid) or {}
			doc = cls.__build_pointer_doc(t_root, t_turns, tk, cid, prev, native_start_step=native_start_step, backend=backend, handoff_target_root=t_root, launcher_turns_dir=l_turns, turn_id=turn_id, t_path=t_path)
			r = ActiveTurnPointer.write(l_turns, cid, doc)
		return r