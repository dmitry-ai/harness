# 2026-12-09 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
from __future__ import annotations
from collections.abc import Mapping
from contextlib import closing, suppress
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse
import hashlib
import json
import os
import re
import sqlite3
_OVERLAY_CANDIDATES = ('.agents/paths.json', '_/\ua616/paths.json', '\ua616/paths.json')
_REDIRECTING_PATH_KEYS = frozenset({'agent_dir', 'data_dir', 'meta_dir', 'turns_dir'})
_REDIRECTING_VAR_KEYS = frozenset({'AGENT_DIR', 'AGENT_DIR_NAME', 'DATA_DIR', 'DATA_DIR_NAME', 'META_DIR_NAME', 'PROJECT_META_ROOT', 'TURNS_DIR'})
_SAFE_DEFAULT_PROFILES = frozenset({'default', 'server', 'upwork', 'v2', 'v2_software', 'v2_upwork'})
_SAFE_DUAL_PROFILES = frozenset({'dual_repo'})
_TRANSCRIPT_UUID_RE = re.compile(r'(?:^|[/\\])brain[/\\]([a-f0-9-]{36})(?:[/\\]|$)', re.IGNORECASE)
_UUID_RE = re.compile(r'[a-f0-9-]{36}')
class HookWorkspaceLocator:
	# @used-by :meth:`HookWorkspaceLocator.expected_open_state()`
	@classmethod
	def __has_competing_cid_state(cls, turns_dir: Path, exp_key: str, cid: str, live: int) -> bool:
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		cid_b, target_name, r = (cid.encode('ascii'), f'{exp_key}.json', False)
		try:
			for sf in turns_dir.iterdir():
				if '.json' != sf.suffix or target_name == sf.name or sf.name.endswith(AUX_TURN_SUFFIXES):
					continue
				if cls.is_link(sf):
					r = True
					break
				raw = sf.read_bytes()
				if cid_b in raw.lower() and cls.__state_competes(raw, cid, live):
					r = True
					break
		except OSError:
			r = True
		return r
	# @used-by :meth:`HookWorkspaceLocator.expected_open_state()`
	@staticmethod
	def __is_matching_open_state(st: Any, active_be: Path, cid: str, live: int) -> bool:
		if not isinstance(st, dict) or 'open' != st.get('status') or st.get('handed_off_to') or cid != str(st.get('conversation_id') or '').strip().lower():
			r = False
		else:
			step, tid, be_raw = (st.get('native_start_step'), str(st.get('native_turn_id') or '').strip().lower(), str(st.get('native_backend') or '').strip())
			step_ok = (isinstance(step, int) and (not isinstance(step, bool)) and live == step) or f'ag-{cid}-{live}' == tid
			be_ok = (not be_raw) or Path(be_raw).resolve() == active_be.resolve()
			r = step_ok and be_ok
		return r
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	@classmethod
	def __overlay_allows(cls, ov_p: Path, *, is_dual: bool) -> bool:
		ov = None
		if (not cls.is_link(ov_p)) and (not cls.is_link(ov_p.parent)) and ov_p.is_file():
			with suppress(OSError, ValueError):
				ov = json.loads(ov_p.read_text(encoding='utf-8-sig'))
		paths_v, vars_v = (ov.get('paths'), ov.get('variables')) if isinstance(ov, dict) else (None, None)
		return isinstance(ov, dict) and False is not ov.get('tracked') and (not ov.get('extends')) and ('profile' not in ov or ov.get('profile') in (_SAFE_DUAL_PROFILES if is_dual else _SAFE_DEFAULT_PROFILES)) and (None is paths_v or (isinstance(paths_v, dict) and (not _REDIRECTING_PATH_KEYS.intersection(paths_v)))) and (None is vars_v or (isinstance(vars_v, dict) and (not _REDIRECTING_VAR_KEYS.intersection(vars_v))))
	# @used-by :meth:`HookWorkspaceLocator.extract_payload_context()`
	@staticmethod
	def __path_from_raw(raw: str) -> Path:
		is_uri = raw.lower().startswith('file://')
		p_str = unquote(urlparse(raw).path) if is_uri else raw
		return Path(p_str[1:] if is_uri and 3 <= len(p_str) and '/' == p_str[0] and ':' == p_str[2] else p_str).resolve()
	# @used-by :meth:`HookWorkspaceLocator.__has_competing_cid_state()`
	@staticmethod
	def __state_competes(raw: bytes, cid: str, live: int) -> bool:
		try:
			st = json.loads(raw.decode('utf-8'))
		except (UnicodeDecodeError, ValueError):
			r = True
		else:
			if not isinstance(st, dict) or cid != str(st.get('conversation_id') or '').strip().lower():
				r = False
			else:
				step, tid = (st.get('native_start_step'), str(st.get('native_turn_id') or '').strip().lower())
				same_step = (isinstance(step, int) and (not isinstance(step, bool)) and live == step) or f'ag-{cid}-{live}' == tid
				r = bool('handed_off' == st.get('status') or st.get('handed_off_to') or same_step)
		return r
	# @used-by :meth:`HookWorkspaceLocator.unwrap_project_root()`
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
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__primary_binding()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__find_parent_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__resolve_child_parent_cid()`
	@staticmethod
	def active_backend(t_path: Path | None, backend_override: Path | None) -> Path | None:
		return Path(backend_override).resolve() if None is not backend_override else (t_path.parents[4].resolve() if None is not t_path and 5 <= len(t_path.parents) and 'brain' == t_path.parents[3].name else None)
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_open_binding()`
	@classmethod
	def expected_open_state(cls, turns_dir: Path, active_be: Path, cid: str, live: int) -> tuple[str, dict[str, Any]] | None:
		identity = ['antigravity', str(active_be.resolve()), cid, f'ag-{cid}-{live}']
		exp_key = hashlib.sha256((json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
		st_p = turns_dir / f'{exp_key}.json'
		r: tuple[str, dict[str, Any]] | None = None
		if st_p.is_file() and (not cls.is_link(st_p)):
			try:
				st = json.loads(st_p.read_bytes().decode('utf-8'))
			except (OSError, UnicodeDecodeError, ValueError):
				st = None
			if cls.__is_matching_open_state(st, active_be, cid, live) and (not cls.__has_competing_cid_state(turns_dir, exp_key, cid, live)):
				r = (str(st.get('key') or exp_key).strip() or exp_key, st)
		return r
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context()`
	# @used-by :meth:`HookWorkspaceLocator.resolve_payload_workspace()`
	@classmethod
	def extract_payload_context(cls, payload: Mapping[str, Any]) -> tuple[str, Path | None, Path | None]:
		t_raw = str(payload.get('transcriptPath') or '').strip()
		cid = str(payload.get('conversationId') or payload.get('sessionId') or '').strip().lower()
		m = _TRANSCRIPT_UUID_RE.search(t_raw) if (not _UUID_RE.fullmatch(cid)) and t_raw else None
		cid = m.group(1).lower() if None is not m else cid
		ws = payload.get('workspacePaths')
		cwd_raw = str(payload.get('cwd') or '').strip() or (ws[0].strip() if isinstance(ws, list) and 1 == len(ws) and isinstance(ws[0], str) else '')
		return (cid if _UUID_RE.fullmatch(cid) else '', cls.__path_from_raw(cwd_raw) if cwd_raw else None, cls.__path_from_raw(t_raw) if t_raw else None)
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__follow_fast_handoff()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fast()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__scan_parent_open_turn()`
	# @used-by :meth:`HookWorkspaceLocator.resolve_payload_workspace()`
	@classmethod
	def fast_turns_dir(cls, start_root: Path) -> tuple[Path, Path] | None:
		cur = cls.unwrap_project_root(start_root)
		dual_dir, def_dir = (cur / '_/\ua616/data/turns', cur / '\ua616/data/turns')
		is_dual = dual_dir.is_dir() or (cur / '_/\ua616').exists() or (cur / '_/\ua66e').exists() or ((cur / '_').is_dir() and (cur / 'code').is_dir())
		ovs = [cur / rel for rel in _OVERLAY_CANDIDATES if (cur / rel).exists() or cls.is_link(cur / rel)]
		if os.environ.get('HARNESS_PATHS_FILE', '').strip() or (ovs and (1 != len(ovs) or (not cls.__overlay_allows(ovs[0], is_dual=is_dual)))):
			r: tuple[Path, Path] | None = None
		elif is_dual:
			r = (cur, dual_dir) if dual_dir.is_dir() and (not any((cls.is_link(s) for s in (cur / '_', cur / '_/\ua616', cur / '_/\ua616/data', dual_dir)))) else None
		else:
			r = (cur, def_dir) if def_dir.is_dir() and (not any((cls.is_link(s) for s in (cur / '\ua616', cur / '\ua616/data', def_dir)))) else None
		return r
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__collect_candidate_paths()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__is_matching_launcher_turn()`
	# @used-by :meth:`Df.Harness.Completion.TurnTelemetryRepository.TurnTelemetryRepository.__read_budget_snapshot()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__atomic_write_json()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.read()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__collect_cid_turns()`
	# @used-by :meth:`HookWorkspaceLocator.__has_competing_cid_state()`
	# @used-by :meth:`HookWorkspaceLocator.__overlay_allows()`
	# @used-by :meth:`HookWorkspaceLocator.expected_open_state()`
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	@staticmethod
	def is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_write_telemetry()`
	@classmethod
	def resolve_payload_workspace(cls, payload: Mapping[str, Any]) -> tuple[str, Path | None, Path | None, tuple[Path, Path] | None]:
		cid, raw_root, t_path = cls.extract_payload_context(payload)
		raw_cid = cid or str(payload.get('conversationId') or payload.get('sessionId') or '').strip()
		return (raw_cid, raw_root, t_path, cls.fast_turns_dir(raw_root) if None is not raw_root else None)
	# 2026-12-09 "Retire turn_budget PreToolGate into post-allow TurnTelemetryRecorder facade": https://github.com/dmitry-ai/harness/issues/642
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__bootstrap_open_binding()`
	# @used-by :meth:`Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.__resolve_child_parent_cid()`
	@staticmethod
	def summary_parent_cid(backend: Path, cid: str) -> str | None:
		db_p, cur, r = (backend / 'conversation_summaries.db', cid.strip().lower(), None)
		if cur and db_p.is_file():
			with suppress(Exception), closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
				seen = {cur}
				for _ in range(8):
					row = conn.execute('SELECT parent_conversation_id FROM conversation_summaries WHERE lower(conversation_id)=?', (cur,)).fetchone()
					nxt = str(row[0] or '').strip().lower() if row else ''
					if not nxt or nxt in seen:
						break
					seen.add(nxt)
					cur, r = (nxt, nxt)
		return r
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
	# @used-by :meth:`HookWorkspaceLocator.fast_turns_dir()`
	@classmethod
	def unwrap_project_root(cls, path: Path) -> Path:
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
