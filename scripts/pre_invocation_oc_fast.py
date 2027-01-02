# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-13 "Add stdlib OpenCode fast-exit to PreInvocation hook": https://github.com/dmitry-ai/harness/issues/697
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import re
import sqlite3
import time
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
_ADV_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
_HANDOFF_DIR = 'handoff-index'
_HANDOFF_INDEX_FILE = 'index-v1.json'
_METER_STEP_KB = 128
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`_maybe_meter_line()`
# @used-by :func:`_migrate_handoff_index()`
# @used-by :func:`drain_advisories_fast()`
# @used-by :func:`has_handoff_fast()`
# @used-by :func:`write_handoff_marker_fast()`
def _adv_safe_key(turn_key: str) -> str:
	return _ADV_KEY_RE.sub('_', str(turn_key or '').strip()).strip('_') or 'turn'
# 2027-01-02
# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
# https://github.com/dmitry-ai/harness/issues/1708
# @used-by :func:`_v3_stage_dir()`
# @used-by :func:`atomic_write_json_fast()`
def _atomic_replace_bytes(stage_d: Path | None, target: Path, payload: bytes) -> bool:
	r = False
	if not _fast_is_link(target):
		try:
			tmp = (_v3_stage_dir(target) if None is stage_d else stage_d) / f'.{target.stem}.{os.getpid()}.{os.urandom(4).hex()}.tmp'
			fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0), 0o600)
			try:
				with os.fdopen(fd, 'wb') as fh:
					fh.write(payload)
					fh.flush()
					_fast_fsync_fd(fh.fileno(), target)
				_fast_replace_retry(tmp, target)
				r = True
			finally:
				tmp.unlink(missing_ok=True)
		except OSError:
			r = False
	return r
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`_scan_transcript_delta()`
def _consume_transcript_stream(fh, offset: int, steps: int, comps: int) -> tuple[int, int, int]:
	carry = b''
	while chunk := fh.read(65536):
		buf = carry + chunk
		parts = buf.split(b'\n')
		carry = parts.pop()
		for ln in parts:
			offset += len(ln) + 1
			if ln.strip():
				steps += 1
				comps += 1 if _is_checkpoint_jsonl_line(ln) else 0
	return (offset, steps, comps)
# 2026-12-31
# "Harden check_pre_invocation fast context writes with stdlib fsync":
# https://github.com/dmitry-ai/harness/issues/1444
# @used-by :func:`_atomic_replace_bytes()`
def _fast_fsync_fd(fd: int, target: Path) -> None:
	skip = False
	if '1' == os.environ.get('HARNESS_TEST_NO_FSYNC'):
		import tempfile
		try:
			target.resolve().relative_to(Path(tempfile.gettempdir()).resolve())
			skip = True
		except ValueError:
			skip = False
	if not skip:
		os.fsync(fd)
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`_atomic_replace_bytes()`
# @used-by :func:`_invalidate_handoff_index()`
# @used-by :func:`_maybe_meter_line()`
# @used-by :func:`_migrate_handoff_index()`
# @used-by :func:`_read_json_dict_fast()`
# @used-by :func:`_scan_transcript_delta()`
# @used-by :func:`_v3_stage_dir()`
# @used-by :func:`drain_advisories_fast()`
# @used-by :func:`has_handoff_fast()`
# @used-by :func:`write_handoff_marker_fast()`
def _fast_is_link(path: Path) -> bool:
	return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
# @used-by :func:`try_fast_exit()`
def _fast_oc_db_pair(payload: dict, backend_override: Path | None) -> tuple[Path | None, Path | None]:
	raw_db = str(payload.get('dbPath') or '').strip()
	src = Path(backend_override) if None is not backend_override else (Path(raw_db) if raw_db else None)
	r: tuple[Path | None, Path | None] = (None, None)
	if None is not src:
		cand = src.resolve()
		if cand.is_file():
			r = (cand.parent, cand)
		elif (cand / 'opencode.db').is_file():
			r = (cand, cand / 'opencode.db')
		elif (cand / 'data/opencode/opencode.db').is_file():
			r = (cand / 'data/opencode', cand / 'data/opencode/opencode.db')
	return r
# @used-by :func:`try_fast_exit()`
def _fast_oc_primary_covered(root: Path, backend: Path, db_p: Path, real_id: str, step: int, helpers: dict) -> tuple[Path, str] | None:
	t_dir = helpers['default_turns_dir'](root)
	st = _fast_oc_turn_covered(t_dir, backend, real_id, step, helpers['has_handoff']) if None is not t_dir else None
	r: tuple[Path, str] | None = None
	if None is not st and None is not t_dir:
		eff_dir = _fast_oc_sync_primary_pointer(root, t_dir, backend, db_p, real_id, step, st, helpers) if 'delivered' != st.get('status') else t_dir
		r = (eff_dir, str(st.get('key') or ''))
	return r
# 2026-12-30
# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
# https://github.com/dmitry-ai/harness/issues/1299
# @used-by :func:`_fast_oc_session_step()`
def _fast_oc_session_row(conn: sqlite3.Connection, cid: str) -> tuple | None:
	col = "COALESCE(agent, '')" if any(('agent' == str(c[1]).lower() for c in conn.execute('PRAGMA table_info(session_v2)'))) else "''"
	row = conn.execute(f"SELECT id, COALESCE(parent_id, ''), {col} FROM session_v2 WHERE id=?", (cid,)).fetchone()
	return row if None is not row else conn.execute(f"SELECT id, COALESCE(parent_id, ''), {col} FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1", (cid,)).fetchone()
# @used-by :func:`try_fast_exit()`
def _fast_oc_session_step(db_p: Path, cid: str) -> tuple[str, str, int | None, tuple[str, str]]:
	# 2026-12-30
	# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
	# https://github.com/dmitry-ai/harness/issues/1299
	r: tuple[str, str, int | None, tuple[str, str]] = ('unavailable', '', None, ('', ''))
	try:
		with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as conn:
			row = _fast_oc_session_row(conn, cid)
			if None is not row:
				real_id, p_id = (str(row[0]), str(row[1]).strip())
				if p_id:
					r = ('child', real_id, None, (p_id, str(row[2]).strip().lower()))
				else:
					u_row = conn.execute("SELECT MAX(seq) FROM session_message WHERE session_id=? AND type='user'", (real_id,)).fetchone()
					r = ('primary', real_id, int(u_row[0]) if u_row and None is not u_row[0] else None, ('', ''))
	except Exception:
		r = ('unavailable', '', None, ('', ''))
	return r
# @used-by :func:`_fast_oc_primary_covered()`
def _fast_oc_sync_primary_pointer(root: Path, t_dir: Path, backend: Path, db_p: Path, real_id: str, step: int, st: dict, helpers: dict) -> Path:
	tk = str(st.get('key') or '')
	h_raw = str(st['handed_off_to'].get('project_root') or '').strip() if 'handed_off' == st.get('status') and isinstance(st.get('handed_off_to'), dict) else ''
	h_path = Path(h_raw).resolve() if h_raw else None
	skip, h_dir, t_st, s_sig = helpers['handoff_target'](t_dir, h_path, tk)
	eff_dir = t_dir.resolve()
	if not skip:
		h_str, l_str = (str(h_path), str(t_dir.resolve())) if None is not h_path else (None, None)
		eff_root, eff_dir = (h_path, h_dir.resolve()) if None is not h_dir and None is not h_path else (root.resolve(), t_dir.resolve())
		doc = {'backend': str(backend.resolve()), 'canon_root': str(eff_root), 'conversation_id': real_id, 'db_path': str(db_p.resolve()), 'handoff_target_root': h_str, 'launcher_turns_dir': l_str, 'native_start_step': step, 'platform': 'opencode', 'role': 'primary', 'schema_version': 1, 'session_id': real_id, 'state_sig': s_sig, 't_path': None, 'turn_id': str((t_st or st).get('native_turn_id') or '').strip() or f'oc-{real_id}-{step}', 'turn_key': tk, 'turns_dir': str(eff_dir), 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())}
		helpers['write_ctx'](t_dir, real_id.lower(), doc)
		if None is not h_dir:
			helpers['write_ctx'](h_dir, real_id.lower(), doc)
	return eff_dir
# @used-by :func:`_fast_oc_primary_covered()`
def _fast_oc_turn_covered(t_dir: Path, backend: Path, real_id: str, step: int, has_handoff) -> dict | None:
	identity = ['opencode', str(backend.resolve()), real_id, f'oc-{real_id}-{step}']
	key = hashlib.sha256((json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
	st_p = t_dir / f'{key}.json'
	r: dict | None = None
	# 2026-12-31
	# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
	# https://github.com/dmitry-ai/harness/issues/1537
	if None is not (st := _read_json_dict_fast(st_p)) and str(st.get('conversation_id') or '').strip().lower() == real_id.lower() and (st.get('native_turn_id') == f'oc-{real_id}-{step}' or step == st.get('native_start_step')):
		status = st.get('status')
		if status in ('delivered', 'handed_off', 'prepared') or (status in ('conflict', 'open') and (not has_handoff(t_dir, real_id.lower()))):
			r = {**st, 'key': str(st.get('key') or key)}
	return r
# @used-by :func:`try_fast_exit()`
def _fast_oc_write_child(root: Path, db_pair: tuple[Path, Path], child: tuple[str, str, str], helpers: dict) -> None:
	t_dir = helpers['default_turns_dir'](root)
	if None is not t_dir:
		# 2026-12-30
		# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
		# https://github.com/dmitry-ai/harness/issues/1299
		backend, db_p = db_pair
		real_id, p_id, agent = child
		helpers['write_ctx'](t_dir, real_id.lower(), {**({'agent': agent} if agent else {}), 'backend': str(backend.resolve()), 'canon_root': str(root.resolve()), 'conversation_id': real_id, 'db_path': str(db_p.resolve()), **({'parent_cid': p_id} if p_id else {}), 'platform': 'opencode', 'role': 'child', 'schema_version': 1, 'session_id': real_id, 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())})
# 2026-12-31
# "Harden check_pre_invocation fast context writes with stdlib fsync":
# https://github.com/dmitry-ai/harness/issues/1444
# @used-by :func:`_atomic_replace_bytes()`
def _fast_replace_retry(src: Path, target: Path) -> None:
	for attempt in range(10):
		try:
			os.replace(src, target)
			break
		except PermissionError:
			if 9 == attempt:
				raise
			time.sleep(0.025)
# 2026-12-31
# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
# https://github.com/dmitry-ai/harness/issues/1537
# @used-by :func:`_migrate_handoff_index()`
# @used-by :func:`write_handoff_marker_fast()`
def _invalidate_handoff_index(idx_dir: Path) -> None:
	if not _fast_is_link(idx_p := idx_dir / _HANDOFF_INDEX_FILE):
		try:
			idx_p.unlink(missing_ok=True)
		except OSError:
			pass
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`_consume_transcript_stream()`
def _is_checkpoint_jsonl_line(raw_line: bytes) -> bool:
	r = False
	if b'CHECKPOINT' in raw_line:
		try:
			parsed = json.loads(raw_line.decode('utf-8'))
			r = isinstance(parsed, dict) and 'CHECKPOINT' == str(parsed.get('type') or '').upper()
		except (UnicodeDecodeError, ValueError):
			r = False
	return r
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`format_covered_injection_fast()`
def _maybe_meter_line(t_dir: Path, turn_key: str, t_path_raw: str) -> str:
	r = ''
	# 2027-01-02
	# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
	# https://github.com/dmitry-ai/harness/issues/1708
	cur_p = _v3_cursor_path(t_dir, _adv_safe_key(turn_key)) if turn_key and t_dir.is_dir() else None
	if t_path_raw and None is not cur_p and (not _fast_is_link(cur_p)):
		cur = _read_adv_cursor(cur_p)
		same = t_path_raw == cur['t_path']
		prev_off, prev_st, prev_co = (cur['t_offset'], cur['t_steps'], cur['t_comps']) if same else (0, 0, 0)
		new_off, steps, kb, comps = _scan_transcript_delta(Path(t_path_raw), prev_off, prev_st, prev_co)
		bucket = kb // _METER_STEP_KB
		emit = (0 < bucket and bucket > cur['meter_bucket']) or (0 < comps and comps > cur['compactions'])
		# 2026-12-31
		# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
		# https://github.com/dmitry-ai/harness/issues/1537
		if emit:
			cur.update({'compactions': max(cur['compactions'], comps), 'meter_bucket': max(cur['meter_bucket'], bucket), 't_comps': comps, 't_offset': new_off, 't_path': t_path_raw, 't_steps': steps})
			atomic_write_json_fast(cur_p, cur)
			r = f'Context Meter: steps={steps}, transcript_kb={kb}, compactions={comps}'
	return r
# 2026-12-31
# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
# https://github.com/dmitry-ai/harness/issues/1537
# @used-by :func:`write_active_context_if_changed_fast()`
def _merge_active_context_payload(target: Path, data: dict) -> tuple[bool, dict]:
	prev = _read_json_dict_fast(target)
	keep = None is not prev and ('aspect_policy_digest' not in data) and bool(data.get('turn_key')) and prev.get('turn_key') == data.get('turn_key') and (None is not data.get('state_sig')) and prev.get('state_sig') == data.get('state_sig') and isinstance(prev.get('aspect_policy_digest'), dict)
	eff = {'aspect_policy_digest': prev['aspect_policy_digest'], **data} if keep and None is not prev else data
	same = None is not prev and ({k: v for k, v in prev.items() if 'updated_at' != k} == {k: v for k, v in eff.items() if 'updated_at' != k})
	return (same, eff)
# 2026-12-31
# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
# https://github.com/dmitry-ai/harness/issues/1537
# @used-by :func:`has_handoff_fast()`
def _migrate_handoff_index(t_dir: Path, cid: str) -> bool:
	found, all_ok, idx_dir = (False, True, t_dir / _HANDOFF_DIR)
	try:
		for p in t_dir.iterdir():
			if p.is_file() and (not _fast_is_link(p)) and '.json' == p.suffix and '-' not in p.stem and b'handed_off' in (raw := p.read_bytes()):
				st = json.loads(raw.decode('utf-8'))
				st_cid = str(st.get('conversation_id') or '').strip().lower() if isinstance(st, dict) and 'handed_off' == st.get('status') else ''
				if st_cid:
					all_ok = write_handoff_marker_fast(t_dir, st_cid) and all_ok
					found = found or _adv_safe_key(st_cid) == cid
		if not all_ok:
			_invalidate_handoff_index(idx_dir)
		else:
			idx_dir.mkdir(exist_ok=True)
			atomic_write_json_fast(idx_dir / _HANDOFF_INDEX_FILE, {'kind': 'handoff_index', 'schema_version': 1})
	except (OSError, ValueError):
		found = True
	return found
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`_maybe_meter_line()`
# @used-by :func:`drain_advisories_fast()`
def _read_adv_cursor(cursor_p: Path) -> dict:
	# 2026-12-31
	# "Remove unused _maybe_status_facts_line helper from pre_invocation_oc_fast":
	# https://github.com/dmitry-ai/harness/issues/1563
	r = {'compactions': 0, 'lines': 0, 'meter_bucket': 0, 't_comps': 0, 't_offset': 0, 't_path': '', 't_steps': 0}
	# 2026-12-31
	# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
	# https://github.com/dmitry-ai/harness/issues/1537
	if None is not (p := _read_json_dict_fast(cursor_p)):
		try:
			r = {'compactions': int(p.get('compactions') or 0), 'lines': int(p.get('lines') or 0), 'meter_bucket': int(p.get('meter_bucket') or 0), 't_comps': int(p.get('t_comps') or 0), 't_offset': int(p.get('t_offset') or 0), 't_path': str(p.get('t_path') or ''), 't_steps': int(p.get('t_steps') or 0)}
		except ValueError:
			pass
	return r
# 2026-12-31
# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
# https://github.com/dmitry-ai/harness/issues/1537
# @used-by :func:`_fast_oc_turn_covered()`
# @used-by :func:`_merge_active_context_payload()`
# @used-by :func:`_read_adv_cursor()`
def _read_json_dict_fast(path: Path) -> dict | None:
	r: dict | None = None
	if path.is_file() and (not _fast_is_link(path)):
		try:
			parsed = json.loads(path.read_bytes().decode('utf-8'))
			r = parsed if isinstance(parsed, dict) else None
		except (OSError, UnicodeDecodeError, ValueError):
			r = None
	return r
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`_maybe_meter_line()`
def _scan_transcript_delta(tp: Path, offset: int, steps: int, comps: int) -> tuple[int, int, int, int]:
	r = (offset, steps, 0, comps)
	try:
		if tp.is_file() and (not _fast_is_link(tp)):
			size = tp.stat().st_size
			if size == offset:
				r = (offset, steps, size // 1024, comps)
			else:
				if size < offset:
					offset, steps, comps = (0, 0, 0)
				with tp.open('rb') as fh:
					fh.seek(offset)
					new_off, new_st, new_co = _consume_transcript_stream(fh, offset, steps, comps)
				r = (new_off, new_st, size // 1024, new_co)
	except OSError:
		r = (offset, steps, 0, comps)
	return r
# 2027-01-02
# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
# https://github.com/dmitry-ai/harness/issues/1708
# @used-by :func:`_maybe_meter_line()`
# @used-by :func:`drain_advisories_fast()`
def _v3_cursor_path(t_dir: Path, safe_key: str) -> Path:
	return (t_dir.parents[2] / '♺/turns' / safe_key / 'advisories.cursor') if 3 <= len(t_dir.parents) and ('ꘖ', 'Ⰿ', '♕') == (t_dir.parents[2].name, t_dir.parents[1].name, t_dir.parent.name) and (t_dir.parent / '.v3-layout.json').is_file() else (t_dir / f'{safe_key}-advisories.cursor')
# 2027-01-02
# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
# https://github.com/dmitry-ai/harness/issues/1708
# @used-by :func:`_atomic_replace_bytes()`
def _v3_stage_dir(target: Path) -> Path:
	target.parent.mkdir(parents=True, exist_ok=True)
	r, p = (target.parent, target.parts)
	if 0 <= (i := next((k for k in range(len(p) - 2) if 'ꘖ' == p[k]), -1)) and ('♺' == p[i + 1] or (i + 2 < len(p) and ('Ⰿ', '♕') == (p[i + 1], p[i + 2]) and (Path(*p[:i + 1]) / 'Ⰿ/♕/.v3-layout.json').is_file())):
		tmp_d, gi = (Path(*p[:i + 1]) / '♺', Path(*p[:i + 1]) / '♺/.gitignore')
		(r := tmp_d / 'atomic-tmp' if 'Ⰿ' == p[i + 1] else target.parent).mkdir(parents=True, exist_ok=True)
		if (not _fast_is_link(gi)) and ((not gi.is_file()) or b'*\n' != gi.read_bytes()):
			_atomic_replace_bytes(tmp_d, gi, b'*\n')
	return r
# 2026-12-31
# "Harden check_pre_invocation fast context writes with stdlib fsync":
# https://github.com/dmitry-ai/harness/issues/1444
# @used-by :func:`_maybe_meter_line()`
# @used-by :func:`_migrate_handoff_index()`
# @used-by :func:`drain_advisories_fast()`
# @used-by :func:`write_active_context_if_changed_fast()`
# @used-by :func:`write_handoff_marker_fast()`
# @used-by tests/201–220/210.py::T210::t10
# @used-by tests/201–220/210.py::T210::t11
# @used-by tests/201–220/210.py::T210::t16
def atomic_write_json_fast(target: Path, data: dict) -> bool:
	# 2026-12-31
	# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
	# https://github.com/dmitry-ai/harness/issues/1537
	# 2027-01-02
	# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
	# https://github.com/dmitry-ai/harness/issues/1708
	return _atomic_replace_bytes(None, target, (json.dumps(data, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`format_covered_injection_fast()`
# @used-by :meth:`Df.Harness.Hook.AdvisoryBus.AdvisoryBus.drain()`
# @used-by tests/201–220/210.py::T210::t16
def drain_advisories_fast(t_dir: Path, turn_key: str) -> list[dict]:
	unseen: list[dict] = []
	if turn_key and t_dir.is_dir():
		safe = _adv_safe_key(turn_key)
		# 2027-01-02
		# "Route check_pre_invocation fast-exit turns and pointers to V3 contours":
		# https://github.com/dmitry-ai/harness/issues/1708
		adv_p, cur_p = (t_dir / f'{safe}-advisories.jsonl', _v3_cursor_path(t_dir, safe))
		if adv_p.is_file() and (not _fast_is_link(adv_p)) and (not _fast_is_link(cur_p)):
			try:
				rows = [parsed for raw in adv_p.read_bytes().split(b'\n') if raw.strip() and isinstance((parsed := json.loads(raw.decode('utf-8'))), dict)]
			except (OSError, UnicodeDecodeError, ValueError):
				rows = []
			cur = _read_adv_cursor(cur_p)
			seen = max(0, int(cur.get('lines') or 0))
			if seen < len(rows):
				unseen = rows[seen:]
				cur['lines'] = len(rows)
				atomic_write_json_fast(cur_p, cur)
	return unseen
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
# @used-by :func:`check_pre_invocation._fast_ag_exit()`
# @used-by :func:`try_fast_exit()`
# @used-by tests/201–220/210.py::T210::t11
# @used-by tests/201–220/210.py::T210::t3
# @used-by tests/201–220/210.py::T210::t4
# @used-by tests/221–240/222.py::T222::t4
def format_covered_injection_fast(t_dir: Path, turn_key: str, t_path_raw: str='') -> dict:
	rows = drain_advisories_fast(t_dir, turn_key)
	parts = [f"[HARNESS ADVISORY] ({row.get('rule_id') or 'ADVISORY'}): {row.get('hint') or ''}" for row in rows if str(row.get('hint') or '').strip()]
	# 2026-12-31
	# "Remove unused _maybe_status_facts_line helper from pre_invocation_oc_fast":
	# https://github.com/dmitry-ai/harness/issues/1563
	if (meter := _maybe_meter_line(t_dir, turn_key, t_path_raw)):
		parts.append(meter)
	return {'injectSteps': [{'systemMessage': {'systemMessage': ' | '.join(parts)}}]} if parts else {}
# 2026-12-31
# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
# https://github.com/dmitry-ai/harness/issues/1537
# @used-by :func:`check_pre_invocation._fast_has_handoff()`
def has_handoff_fast(t_dir: Path, cid: str) -> bool:
	safe_cid, idx_dir = (_adv_safe_key(str(cid or '').strip().lower()), t_dir / _HANDOFF_DIR)
	marker, idx_p = (idx_dir / f'{safe_cid}.json', idx_dir / _HANDOFF_INDEX_FILE)
	if _fast_is_link(t_dir) or _fast_is_link(idx_dir) or _fast_is_link(marker) or _fast_is_link(idx_p) or marker.is_file():
		r = True
	else:
		r = False if idx_p.is_file() else _migrate_handoff_index(t_dir, safe_cid)
	return r
# @used-by :func:`check_pre_invocation._try_fast_exit()`
def try_fast_exit(payload: dict, backend_override: Path | None, helpers: dict) -> dict | None:
	raw_cid = str(payload.get('conversationId') or payload.get('sessionId') or '').strip()
	root = helpers['resolve_root'](payload) if raw_cid.startswith('ses_') else None
	if None is root:
		r: dict | None = {}
	else:
		r = None
		backend, db_p = _fast_oc_db_pair(payload, backend_override)
		if None is not backend and None is not db_p:
			# 2026-12-30
			# "Persist child parent_cid and agent in fast-exit PreInvocation hooks":
			# https://github.com/dmitry-ai/harness/issues/1299
			p_status, real_id, step, (p_id, agent) = _fast_oc_session_step(db_p, raw_cid)
			if 'primary' == p_status and None is not step and None is not (cov := _fast_oc_primary_covered(root, backend, db_p, real_id, step, helpers)):
				# 2026-12-31
				# "Implement AdvisoryBus with covered PreInvocation drain":
				# https://github.com/dmitry-ai/harness/issues/1494
				r = format_covered_injection_fast(cov[0], cov[1])
			elif 'child' == p_status:
				_fast_oc_write_child(root, (backend, db_p), (real_id, p_id, agent), helpers)
				r = {}
	return r
# 2026-12-31
# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
# https://github.com/dmitry-ai/harness/issues/1537
# @used-by :func:`check_pre_invocation._fast_write_active_context()`
def write_active_context_if_changed_fast(target: Path, data: dict) -> None:
	same, eff = _merge_active_context_payload(target, data)
	if not same:
		atomic_write_json_fast(target, eff)
# 2026-12-31
# "Eliminate per-step turns_dir scans and redundant fsync writes in PreInvocation fast-exit":
# https://github.com/dmitry-ai/harness/issues/1537
# @used-by :func:`Df.Harness.lib.completion_recovery._handoff_single_turn()`
# @used-by :func:`_migrate_handoff_index()`
# @used-by tests/201–220/210.py::T210::t16
def write_handoff_marker_fast(t_dir: Path, cid: str, target_root: str='') -> bool:
	cid_low, idx_dir, r = (str(cid or '').strip().lower(), t_dir / _HANDOFF_DIR, False)
	if cid_low and t_dir.is_dir() and (not _fast_is_link(t_dir)) and (not _fast_is_link(idx_dir)):
		try:
			idx_dir.mkdir(exist_ok=True)
			r = atomic_write_json_fast(idx_dir / f'{_adv_safe_key(cid_low)}.json', {'conversation_id': cid_low, 'kind': 'handoff_marker', 'schema_version': 1, **({'target_root': target_root} if target_root else {})})
		except OSError:
			r = False
		if not r:
			_invalidate_handoff_index(idx_dir)
	return r