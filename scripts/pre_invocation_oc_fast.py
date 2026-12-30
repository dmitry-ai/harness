# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-13 "Add stdlib OpenCode fast-exit to PreInvocation hook": https://github.com/dmitry-ai/harness/issues/697
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import time
# 2026-12-31
# "Harden check_pre_invocation fast context writes with stdlib fsync":
# https://github.com/dmitry-ai/harness/issues/1444
# @used-by :func:`atomic_write_json_fast()`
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
def _fast_oc_primary_covered(root: Path, backend: Path, db_p: Path, real_id: str, step: int, helpers: dict) -> bool:
	t_dir = helpers['default_turns_dir'](root)
	st = _fast_oc_turn_covered(t_dir, backend, real_id, step, helpers['has_handoff']) if None is not t_dir else None
	if None is not st and None is not t_dir and 'delivered' != st.get('status'):
		_fast_oc_sync_primary_pointer(root, t_dir, backend, db_p, real_id, step, st, helpers)
	return None is not st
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
def _fast_oc_sync_primary_pointer(root: Path, t_dir: Path, backend: Path, db_p: Path, real_id: str, step: int, st: dict, helpers: dict) -> None:
	tk = str(st.get('key') or '')
	h_raw = str(st['handed_off_to'].get('project_root') or '').strip() if 'handed_off' == st.get('status') and isinstance(st.get('handed_off_to'), dict) else ''
	h_path = Path(h_raw).resolve() if h_raw else None
	skip, h_dir, t_st, s_sig = helpers['handoff_target'](t_dir, h_path, tk)
	if not skip:
		h_str, l_str = (str(h_path), str(t_dir.resolve())) if None is not h_path else (None, None)
		eff_root, eff_dir = (h_path, h_dir.resolve()) if None is not h_dir and None is not h_path else (root.resolve(), t_dir.resolve())
		doc = {'backend': str(backend.resolve()), 'canon_root': str(eff_root), 'conversation_id': real_id, 'db_path': str(db_p.resolve()), 'handoff_target_root': h_str, 'launcher_turns_dir': l_str, 'native_start_step': step, 'platform': 'opencode', 'role': 'primary', 'schema_version': 1, 'session_id': real_id, 'state_sig': s_sig, 't_path': None, 'turn_id': str((t_st or st).get('native_turn_id') or '').strip() or f'oc-{real_id}-{step}', 'turn_key': tk, 'turns_dir': str(eff_dir), 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())}
		helpers['write_ctx'](t_dir, real_id.lower(), doc)
		if None is not h_dir:
			helpers['write_ctx'](h_dir, real_id.lower(), doc)
# @used-by :func:`_fast_oc_primary_covered()`
def _fast_oc_turn_covered(t_dir: Path, backend: Path, real_id: str, step: int, has_handoff) -> dict | None:
	identity = ['opencode', str(backend.resolve()), real_id, f'oc-{real_id}-{step}']
	key = hashlib.sha256((json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
	st_p = t_dir / f'{key}.json'
	r: dict | None = None
	if st_p.is_file():
		try:
			st = json.loads(st_p.read_bytes().decode('utf-8'))
		except (OSError, ValueError):
			st = None
		if isinstance(st, dict) and str(st.get('conversation_id') or '').strip().lower() == real_id.lower() and (st.get('native_turn_id') == f'oc-{real_id}-{step}' or step == st.get('native_start_step')):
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
# @used-by :func:`atomic_write_json_fast()`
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
# "Harden check_pre_invocation fast context writes with stdlib fsync":
# https://github.com/dmitry-ai/harness/issues/1444
# @used-by :func:`check_pre_invocation._fast_write_active_context()`
def atomic_write_json_fast(target: Path, data: dict) -> None:
	tmp = target.parent / f'.{target.stem}.{os.getpid()}.{os.urandom(4).hex()}.tmp'
	flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_BINARY', 0)
	try:
		fd = os.open(str(tmp), flags, 0o600)
		try:
			with os.fdopen(fd, 'wb') as fh:
				fh.write((json.dumps(data, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				fh.flush()
				_fast_fsync_fd(fh.fileno(), target)
			_fast_replace_retry(tmp, target)
		finally:
			try:
				tmp.unlink(missing_ok=True)
			except OSError:
				pass
	except OSError:
		pass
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
			if 'primary' == p_status and None is not step and _fast_oc_primary_covered(root, backend, db_p, real_id, step, helpers):
				r = {}
			elif 'child' == p_status:
				_fast_oc_write_child(root, (backend, db_p), (real_id, p_id, agent), helpers)
				r = {}
	return r