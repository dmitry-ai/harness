# 2026-11-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from contextlib import closing
from pathlib import Path
from urllib.parse import unquote, urlparse
import hashlib
import json
import os
import re
import sqlite3
import sys
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
import time
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
_OVERLAY_CANDIDATES = ('.agents/paths.json', '_/\ua616/paths.json', '\ua616/paths.json')
_REDIRECTING_PATH_KEYS = frozenset({'agent_dir', 'data_dir', 'meta_dir', 'turns_dir'})
_REDIRECTING_VAR_KEYS = frozenset({'AGENT_DIR', 'AGENT_DIR_NAME', 'DATA_DIR', 'DATA_DIR_NAME', 'META_DIR_NAME', 'PROJECT_META_ROOT', 'TURNS_DIR'})
_SAFE_DEFAULT_PROFILES = frozenset({'default', 'server', 'upwork', 'v2', 'v2_software', 'v2_upwork'})
_UUID_RE = re.compile(r'[a-f0-9-]{36}')
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# @used-by :func:`_is_binding_violation()`
def _binding_violation_message(exc: ValueError, canon_root: Path, conversation_id: str, backend: Path) -> str | None:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_binding_violation_message
	return dfh_binding_violation_message(exc, canon_root, conversation_id, backend)
# @used-by :func:`_binding_violation_message()`
# @used-by :func:`_expected_turn_key()`
# @used-by :func:`_format_turn_begin_message()`
# @used-by :func:`_is_tracked_and_non_umbrella()`
# @used-by :func:`_latest_completed_user_step()`
# @used-by :func:`_pre_flush_begin_context()`
# @used-by :func:`_resolve_ag_paths()`
# @used-by :func:`_resolve_pre_invocation_target()`
# @used-by :func:`_resolve_root()`
# @used-by :func:`_routed_pre_invocation_root()`
# @used-by :func:`_scratch_answer_path()`
# @used-by :func:`_summary_primary_status()`
# @used-by :func:`_terminate_error()`
# @used-by :func:`_try_fast_exit()`
# @used-by :func:`_turn_step_already_covered()`
# @used-by :func:`_turns_dir()`
# @used-by :func:`evaluate_pre_invocation_payload()`
def _ensure_scripts_on_path() -> None:
	scripts_dir = str(Path(__file__).resolve().parent)
	if scripts_dir not in sys.path:
		sys.path.insert(0, scripts_dir)
# @used-by unused
def _expected_turn_key(backend: Path, conversation_id: str, start_step: int) -> str:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
	return dfh_expected_turn_key(backend, conversation_id, start_step)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`_fast_ag_exit()`
def _fast_backend(t_path_raw: str, backend_override: Path | None) -> Path | None:
	cand: Path | None = None
	if None is not backend_override:
		cand = Path(backend_override).resolve()
	elif t_path_raw:
		tp = Path(t_path_raw).resolve()
		if 5 <= len(tp.parents) and 'brain' == tp.parents[3].name:
			cand = tp.parents[4].resolve()
	return cand if None is not cand and (cand / 'conversation_summaries.db').is_file() else None
# @used-by :func:`_fast_handoff_target()`
# @used-by :func:`_fast_primary_covered()`
# @used-by :func:`_fast_write_child_context()`
# @used-by :func:`_try_fast_exit()`
def _fast_default_turns_dir(root: Path) -> Path | None:
	t_dir = root / '\ua616/data/turns'
	r: Path | None = None
	if not os.environ.get('HARNESS_PATHS_FILE', '').strip() and t_dir.is_dir() and (not _fast_is_dual_repo(root)) and (not any((_fast_is_link(seg) for seg in (root / '\ua616', root / '\ua616/data', t_dir)))):
		ovs = [root / rel for rel in _OVERLAY_CANDIDATES if (root / rel).exists() or _fast_is_link(root / rel)]
		if 0 == len(ovs) or (1 == len(ovs) and _fast_overlay_allows_default(ovs[0])):
			r = t_dir
	return r
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# @used-by :func:`_fast_handoff_target()`
def _fast_file_sig(path: Path | None) -> list[int] | None:
	r: list[int] | None = None
	if None is not path:
		try:
			r = [(st := path.stat()).st_mtime_ns, st.st_size]
		except OSError:
			r = None
	return r
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# @used-by :func:`_fast_sync_primary_pointer()`
# @used-by :func:`_try_fast_exit()`
# @used-by :meth:`test_abandoned_active_turn_pointer_cleanup.AbandonedActiveTurnPointerCleanupTests.test_05_handed_off_sync_skips_abandoned_target_in_gate_and_fast_exit()`
def _fast_handoff_target(t_dir: Path, h_path: Path | None, tk: str) -> tuple[bool, Path | None, dict | None, list[int] | None]:
	skip, h_dir, t_st, sig_p = (False, None, None, None if None is not h_path else (t_dir / f'{tk}.json'))
	cand_dir = _fast_default_turns_dir(h_path) if None is not h_path else None
	h_file = (cand_dir / f'{tk}.json') if None is not cand_dir and cand_dir.resolve() != t_dir.resolve() else None
	if None is not h_file and h_file.is_file():
		try:
			parsed = json.loads(h_file.read_bytes().decode('utf-8'))
			t_st = parsed if isinstance(parsed, dict) else None
		except (OSError, ValueError):
			t_st = None
		# 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699
		if None is not t_st and t_st.get('status') in ('abandoned', 'delivered'):
			skip, t_st, sig_p = (True, None, None)
		else:
			h_dir, sig_p = (cand_dir, h_file)
	return (skip, h_dir, t_st, _fast_file_sig(sig_p))
# @used-by :func:`_fast_turn_covered()`
# @used-by :func:`_try_fast_exit()`
def _fast_has_handoff(t_dir: Path, cid: str) -> bool:
	cid_b = cid.encode('ascii')
	r = False
	try:
		for p in t_dir.iterdir():
			if p.is_file() and '.json' == p.suffix and '-' not in p.stem:
				raw = p.read_bytes()
				if b'handed_off' in raw and cid_b in raw.lower():
					r = True
					break
	except OSError:
		r = True
	return r
# @used-by :func:`_fast_default_turns_dir()`
def _fast_is_dual_repo(root: Path) -> bool:
	return (root / '_/\ua616').exists() or (root / '_/\ua66e').exists() or ((root / '_').is_dir() and (root / 'code').is_dir())
# @used-by :func:`_fast_default_turns_dir()`
# @used-by :func:`_fast_overlay_allows_default()`
# @used-by :func:`_fast_write_active_context()`
def _fast_is_link(p: Path) -> bool:
	return p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction())
# @used-by :func:`_fast_primary_covered()`
def _fast_latest_user_step(backend: Path, cid: str) -> int | None:
	conv_db = backend / 'conversations' / f'{cid}.db'
	r: int | None = None
	if conv_db.is_file():
		try:
			with closing(sqlite3.connect(conv_db.resolve().as_uri() + '?mode=ro', uri=True)) as conn:
				row = conn.execute('SELECT MAX(idx) FROM steps WHERE step_type=14 AND status IN (3,5)').fetchone()
				r = int(row[0]) if row and None is not row[0] else None
		except Exception:
			r = None
	return r
# @used-by :func:`_fast_default_turns_dir()`
def _fast_overlay_allows_default(ov_p: Path) -> bool:
	r = False
	if (not _fast_is_link(ov_p)) and (not _fast_is_link(ov_p.parent)) and ov_p.is_file():
		try:
			ov = json.loads(ov_p.read_text(encoding='utf-8-sig'))
		except (OSError, ValueError):
			r = False
		else:
			r = isinstance(ov, dict) and _fast_overlay_dict_safe(ov)
	return r
# @used-by :func:`_fast_overlay_allows_default()`
def _fast_overlay_dict_safe(ov: dict) -> bool:
	paths_v, vars_v = (ov.get('paths'), ov.get('variables'))
	if False is ov.get('tracked') or ov.get('extends') or ('profile' in ov and ov.get('profile') not in _SAFE_DEFAULT_PROFILES):
		r = False
	elif None is not paths_v and (not isinstance(paths_v, dict) or bool(_REDIRECTING_PATH_KEYS.intersection(paths_v))):
		r = False
	else:
		r = None is vars_v or (isinstance(vars_v, dict) and (not _REDIRECTING_VAR_KEYS.intersection(vars_v)))
	return r
# @used-by :func:`_fast_resolve_root()`
# @used-by :func:`_fast_sync_primary_pointer()`
def _fast_path_from_raw(raw: str) -> Path:
	if raw.lower().startswith('file://'):
		p_str = unquote(urlparse(raw).path)
		if 3 <= len(p_str) and '/' == p_str[0] and ':' == p_str[2]:
			p_str = p_str[1:]
		r = Path(p_str).resolve()
	else:
		r = Path(raw).resolve()
	return r
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# @used-by :func:`_fast_ag_exit()`
def _fast_primary_covered(root: Path, backend: Path, cid: str, t_path_raw: str='') -> bool:
	t_dir = _fast_default_turns_dir(root)
	step = _fast_latest_user_step(backend, cid) if None is not t_dir else None
	st = _fast_turn_covered(t_dir, backend, cid, step) if None is not t_dir and None is not step else None
	if None is not st and None is not t_dir and None is not step and 'delivered' != st.get('status'):
		_fast_sync_primary_pointer(root, t_dir, backend, cid, step, st, t_path_raw)
	return None is not st
# @used-by :func:`_fast_ag_exit()`
# @used-by :func:`_try_fast_exit()`
def _fast_resolve_root(payload: dict) -> Path | None:
	cwd_raw = str(payload.get('cwd') or '').strip()
	ws = payload.get('workspacePaths')
	raw = cwd_raw or (ws[0].strip() if isinstance(ws, list) and 1 == len(ws) and isinstance(ws[0], str) else '')
	return _fast_path_from_raw(raw) if raw else None
# @used-by :func:`_fast_ag_exit()`
def _fast_summary_primary(backend: Path, cid: str) -> str:
	r = 'unavailable'
	try:
		with closing(sqlite3.connect((backend / 'conversation_summaries.db').resolve().as_uri() + '?mode=ro', uri=True)) as conn:
			row = conn.execute('SELECT parent_conversation_id FROM conversation_summaries WHERE conversation_id=?', (cid,)).fetchone()
			if None is not row:
				r = 'child' if bool(row[0]) else 'primary'
	except Exception:
		r = 'unavailable'
	return r
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# @used-by :func:`_fast_primary_covered()`
def _fast_sync_primary_pointer(root: Path, t_dir: Path, backend: Path, cid: str, step: int, st: dict, t_path_raw: str) -> None:
	tk = str(st.get('key') or '')
	h_raw = str(st['handed_off_to'].get('project_root') or '').strip() if 'handed_off' == st.get('status') and isinstance(st.get('handed_off_to'), dict) else ''
	h_path = Path(h_raw).resolve() if h_raw else None
	skip, h_dir, t_st, s_sig = _fast_handoff_target(t_dir, h_path, tk)
	if not skip:
		h_str, l_str = (str(h_path), str(t_dir.resolve())) if None is not h_path else (None, None)
		eff_root, eff_dir = (h_path, h_dir.resolve()) if None is not h_dir and None is not h_path else (root.resolve(), t_dir.resolve())
		doc = {'backend': str(backend.resolve()), 'canon_root': str(eff_root), 'conversation_id': cid, 'handoff_target_root': h_str, 'launcher_turns_dir': l_str, 'native_start_step': step, 'role': 'primary', 'schema_version': 1, 'state_sig': s_sig, 't_path': str(_fast_path_from_raw(t_path_raw)) if t_path_raw else None, 'turn_id': str((t_st or st).get('native_turn_id') or '').strip() or f'ag-{cid}-{step}', 'turn_key': tk, 'turns_dir': str(eff_dir), 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())}
		_fast_write_active_context(t_dir, cid, doc)
		if None is not h_dir:
			_fast_write_active_context(h_dir, cid, doc)
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# @used-by :func:`_fast_primary_covered()`
def _fast_turn_covered(t_dir: Path, backend: Path, cid: str, step: int) -> dict | None:
	identity = ['antigravity', str(backend.resolve()), cid, f'ag-{cid}-{step}']
	key = hashlib.sha256((json.dumps(identity, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
	st_p = t_dir / f'{key}.json'
	r: dict | None = None
	if st_p.is_file():
		try:
			st = json.loads(st_p.read_bytes().decode('utf-8'))
		except (OSError, ValueError):
			st = None
		if isinstance(st, dict) and str(st.get('conversation_id') or '').strip().lower() == cid and (st.get('native_turn_id') == f'ag-{cid}-{step}' or step == st.get('native_start_step')):
			status = st.get('status')
			if status in ('delivered', 'handed_off', 'prepared') or (status in ('conflict', 'open') and (not _fast_has_handoff(t_dir, cid))):
				r = {**st, 'key': str(st.get('key') or key)}
	return r
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# @used-by :func:`_fast_sync_primary_pointer()`
# @used-by :func:`_fast_write_child_context()`
# @used-by :func:`_try_fast_exit()`
def _fast_write_active_context(t_dir: Path, cid: str, data: dict) -> None:
	target = t_dir / f'{cid}-active-context.json'
	if not _fast_is_link(target):
		tmp = t_dir / f'.{cid}-active-context.{os.getpid()}.{os.urandom(4).hex()}.tmp'
		try:
			with os.fdopen(os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as fh:
				fh.write((json.dumps(data, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
			os.replace(tmp, target)
		except OSError:
			try:
				tmp.unlink(missing_ok=True)
			except OSError:
				pass
# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
# @used-by :func:`_fast_ag_exit()`
def _fast_write_child_context(root: Path, backend: Path, cid: str) -> None:
	t_dir = _fast_default_turns_dir(root)
	if None is not t_dir:
		_fast_write_active_context(t_dir, cid, {'backend': str(backend.resolve()), 'canon_root': str(root.resolve()), 'conversation_id': cid, 'role': 'child', 'schema_version': 1, 'updated_at': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())})
# @used-by unused
def _format_turn_begin_message(canon_root: Path, res: dict) -> dict:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_format_turn_begin_message
	return dfh_format_turn_begin_message(canon_root, res)
# @used-by unused
def _is_binding_violation(exc: ValueError, canon_root: Path, conversation_id: str, backend: Path) -> bool:
	return None is not _binding_violation_message(exc, canon_root, conversation_id, backend)
# @used-by unused
def _is_tracked_and_non_umbrella(root: Path, *, projects_dirs=None) -> tuple[bool, Path]:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_stop_ops import dfh_tracked_workspace
	return dfh_tracked_workspace(root, projects_dirs=projects_dirs)
# @used-by unused
def _latest_completed_user_step(conversations_dir: Path, conversation_id: str) -> int | None:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_latest_completed_user_step
	return dfh_latest_completed_user_step(conversations_dir, conversation_id)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`evaluate_pre_invocation_payload()`
def _lazy_begin(*args, **kwargs):
	from agent_tools import completion
	return completion.begin(*args, **kwargs)
# @used-by :func:`evaluate_pre_invocation_payload()`
def _lazy_settings():
	from agent_tools import runtime
	return runtime.settings()
# @used-by unused
def _pre_flush_begin_context(brain_dir: Path, conversations_dir: Path, conversation_id: str):
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_pre_flush_begin_context
	return dfh_pre_flush_begin_context(brain_dir, conversations_dir, conversation_id)
# @used-by unused
def _resolve_ag_paths(conversation_id: str, t_path: Path | None=None, backend_override: Path | None=None) -> tuple[Path, Path, Path, Path, Path]:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_stop_ops import dfh_resolve_ag_hook_paths
	from agent_tools import runtime
	return dfh_resolve_ag_hook_paths(conversation_id, t_path=t_path, backend_override=backend_override, settings_fn=runtime.settings)
# @used-by unused
def _resolve_pre_invocation_target(canon_root: Path, backend: Path, conversation_id: str, max_user_step: int, brain_dir: Path, conversations_dir: Path, t_path: Path | None) -> Path | None:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_resolve_pre_invocation_target
	return dfh_resolve_pre_invocation_target(canon_root, backend, conversation_id, max_user_step, brain_dir, conversations_dir, t_path)
# @used-by unused
def _resolve_root(payload: dict) -> Path | None:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_resolve_hook_root
	return dfh_resolve_hook_root(payload)
# @used-by :func:`test_contract_invariants._run_routing_parity_case()`
def _routed_pre_invocation_root(canon_root: Path, conversation_id: str, max_user_step: int, brain_dir: Path, conversations_dir: Path, t_path: Path | None) -> Path:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_routed_pre_invocation_root
	return dfh_routed_pre_invocation_root(canon_root, conversation_id, max_user_step, brain_dir, conversations_dir, t_path)
# @used-by unused
def _scratch_answer_path(canon_root: Path, turn_key: str) -> str:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_scratch_answer_path
	return dfh_scratch_answer_path(canon_root, turn_key)
# @used-by unused
def _summary_primary_status(conversations_db: Path, conversation_id: str) -> str:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_summary_primary_status
	return dfh_summary_primary_status(conversations_db, conversation_id)
# @used-by unused
def _terminate_error(message: str) -> dict:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_terminate_error
	return dfh_terminate_error(message)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
# @used-by :func:`_try_fast_exit()`
def _fast_ag_exit(payload: dict, backend_override: Path | None) -> dict | None:
	r: dict | None = None
	cid = str(payload.get('conversationId') or payload.get('sessionId') or '').strip().lower()
	root = _fast_resolve_root(payload) if cid and _UUID_RE.fullmatch(cid) else None
	if None is root:
		r = {}
	else:
		t_path_raw = str(payload.get('transcriptPath') or '').strip()
		backend = _fast_backend(t_path_raw, backend_override)
		if None is not backend:
			p_status = _fast_summary_primary(backend, cid)
			# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
			if 'primary' == p_status and _fast_primary_covered(root, backend, cid, t_path_raw):
				r = {}
			elif 'child' == p_status:
				_fast_write_child_context(root, backend, cid)
				r = {}
	return r
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`evaluate_pre_invocation_payload()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_06_pre_invocation_fast_exit_and_gate_write_primary_and_child_pointers()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_fails_closed_on_missing_corrupt_or_empty_conv_db()`
# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_respects_canonical_overlays_and_dual_repo_layouts()`
# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_skips_heavy_imports_and_preserves_handoff()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_05_opencode_handoff_routing_and_pre_tool_use_no_typeerror()`
# @used-by :meth:`test_opencode_pre_invocation_fast_exit.OpenCodePreInvocationFastExitTests.test_01_fast_exit_covers_primary_and_child_without_heavy_imports()`
# @used-by :meth:`test_opencode_pre_invocation_fast_exit.OpenCodePreInvocationFastExitTests.test_02_fast_exit_covers_handoff_and_never_resurrects_delivered()`
# @used-by :meth:`test_opencode_pre_invocation_fast_exit.OpenCodePreInvocationFastExitTests.test_03_fast_exit_fails_closed_on_abandoned_uncovered_corrupt_and_overlay()`
def _try_fast_exit(payload: dict, *, backend_override: Path | None=None) -> dict | None:
	if not isinstance(payload, dict):
		r: dict | None = {}
	elif 'opencode' == str(payload.get('platform') or '').strip().lower() or (str(payload.get('conversationId') or payload.get('sessionId') or '').strip().startswith('ses_') and bool(str(payload.get('dbPath') or '').strip()) and (not str(payload.get('transcriptPath') or '').strip())):
		# 2026-12-13 "Add stdlib OpenCode fast-exit to PreInvocation hook": https://github.com/dmitry-ai/harness/issues/697
		_ensure_scripts_on_path()
		import pre_invocation_oc_fast
		r = pre_invocation_oc_fast.try_fast_exit(payload, backend_override, {'default_turns_dir': _fast_default_turns_dir, 'handoff_target': _fast_handoff_target, 'has_handoff': _fast_has_handoff, 'resolve_root': _fast_resolve_root, 'write_ctx': _fast_write_active_context})
	else:
		r = _fast_ag_exit(payload, backend_override)
	return r
# @used-by unused
def _turn_step_already_covered(t_dir: Path, backend: Path, conversation_id: str, max_user_step: int) -> bool:
	_ensure_scripts_on_path()
	from Df.Harness.lib.hook_pre_invocation_ops import dfh_turn_step_already_covered
	return dfh_turn_step_already_covered(t_dir, backend, conversation_id, max_user_step)
# @used-by :meth:`test_df_harness_lib_s10.DfHarnessLibS10Tests.test_hook_and_transcript_callers_delegate_to_df_harness()`
def _turns_dir(canon_root: Path) -> Path:
	_ensure_scripts_on_path()
	from Df.Harness.lib.journal import dfh_turns_dir
	return dfh_turns_dir(canon_root, explicit_only=True)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`git_fixture_cache._dispatch_hook()`
# @used-by :func:`main()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_06_pre_invocation_fast_exit_and_gate_write_primary_and_child_pointers()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_07_handoff_fast_exit_and_replay_pipeline_zero_launcher_orphans()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_10_r2_fail_closed_backend_missing_step_and_delivered_fast_exit_no_resurrect()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_11_r2_same_step_handoff_invalidates_stale_launcher_pointer_and_cleans_on_delivery()`
# @used-by :meth:`test_active_turn_pointer.ActiveTurnPointerTests.test_12_r3_handed_off_delivered_no_resurrect_and_missing_target_pointer_backfill()`
# @used-by :meth:`test_continuation_binding.AntigravityContinuationTests.test_quoted_and_non_leading_upwork_init_never_override_or_poison_and_support_cross_platform_commands()`
# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_fails_closed_on_missing_corrupt_or_empty_conv_db()`
# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_respects_canonical_overlays_and_dual_repo_layouts()`
# @used-by :meth:`test_lazy_startup_and_native_reuse.LazyStartupAndNativeReuseTests.test_pre_invocation_fast_exit_skips_heavy_imports_and_preserves_handoff()`
# @used-by :meth:`test_nested_workspace_tracking.NestedWorkspaceTrackingTests.test_02_pre_invocation_e2e_initializes_empty_nested_project_without_ancestor_writes()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup()`
# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_05_opencode_handoff_routing_and_pre_tool_use_no_typeerror()`
# @used-by :meth:`test_opencode_pre_invocation_fast_exit.OpenCodePreInvocationFastExitTests.test_01_fast_exit_covers_primary_and_child_without_heavy_imports()`
# @used-by :meth:`test_tdd_completion.TddTurnCompletionAndCliTests.test_cli_ratchet_ok_and_tdd_check_commands()`
# @used-by :meth:`test_turn_begin_ux_and_receipt_repo.TurnBeginUxAndReceiptRepoTests.test_begin_result_and_pre_invocation_emit_conversation_id_and_runnable_command()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_pre_invocation_hook_idempotent_turn_begin_child_skip_terminate_and_dry_run()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_registered_empty_launcher_project_tracks_pre_init_failures_and_hands_off_to_daily_project()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
# @used-by :meth:`test_turn_routing_and_handoff_m6.TurnRoutingAndHandoffM6Tests.test_pre_invocation_allows_new_job_in_launcher_instead_of_routing()`
# @used-by :meth:`test_turn_routing_and_handoff_m6.TurnRoutingAndHandoffM6Tests.test_pre_invocation_fast_exits_on_same_turn1_handed_off_step()`
# @used-by :meth:`test_turn_routing_and_handoff_m6.TurnRoutingAndHandoffM6Tests.test_pre_invocation_routes_turn2_handed_off_to_daily_without_launcher_orphan()`
def evaluate_pre_invocation_payload(payload: dict, *, backend_override: Path | None=None) -> dict:
	fast = _try_fast_exit(payload, backend_override=backend_override)
	if None is not fast:
		r = fast
	else:
		_ensure_scripts_on_path()
		from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
		r = PreInvocationGate(payload, backend_override=backend_override, settings_fn=_lazy_settings, begin_fn=_lazy_begin).run()
	return r
# @used-by :mod:`check_pre_invocation`
def main() -> None:
	out: dict = {}
	try:
		raw = sys.stdin.read()
		if raw.strip():
			out = evaluate_pre_invocation_payload(json.loads(raw))
	except Exception:
		out = {}
	sys.stdout.write(json.dumps(out, ensure_ascii=False))
if '__main__' == __name__:
	main()