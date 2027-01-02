# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from urllib.parse import unquote, urlparse
import json
import os
import sys
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
_FAST_EXEMPT_ROLES = frozenset({'arch', 'arch-auditor', 'arch-strategist', 'freestyle-oracle', 'strategist', 'upwork-aa'})
_NON_PRIMARY_ROLES = _FAST_EXEMPT_ROLES | frozenset({'child'})
_OVERLAY_RELS = ('.agents/paths.json', '_/ꘖ/paths.json', 'ꘖ/paths.json')
# 2027-01-02
# "Route check_post_tool_delta fast-path turns and pointers to V3 contours":
# https://github.com/dmitry-ai/harness/issues/1709
_REDIRECTING_PATH_KEYS = frozenset({'agent_dir', 'data_dir', 'meta_dir', 'temp_dir', 'tracked_dir', 'turns_dir'})
_REDIRECTING_VAR_KEYS = frozenset({'AGENT_DIR', 'AGENT_DIR_NAME', 'ARTIFACTS_DIR_NAME', 'DATA_DIR', 'DATA_DIR_NAME', 'DELIVERABLES_DIR_NAME', 'META_DIR_NAME', 'PROJECT_META_ROOT', 'RECYCLABLE_DIR_NAME', 'TEMP_DIR', 'TRACKED_DIR', 'TURNS_DIR'})
_SAFE_V3_PROFILES = frozenset({'default', 'server', 'upwork', 'v2', 'v2_software', 'v2_upwork', 'v3', 'v3_software', 'v3_upwork'})
# 2026-12-31
# "Widen Antigravity shell hook matchers with legacy parity":
# https://github.com/dmitry-ai/harness/issues/1493
_SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :func:`evaluate_post_tool_payload()`
def _ensure_scripts_on_path() -> None:
	scripts_dir = str(Path(__file__).resolve().parent)
	if scripts_dir not in sys.path:
		sys.path.insert(0, scripts_dir)
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
# @used-by :func:`_fast_turns_dir()`
# @used-by :func:`_read_json_dict()`
# @used-by :func:`_v3_overlay_safe()`
def _fast_is_link(p: Path) -> bool:
	return p.is_symlink() or (hasattr(p, 'is_junction') and p.is_junction())
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
# @used-by :func:`_fast_turns_dir()`
def _fast_path_from_raw(raw: str) -> Path | None:
	try:
		if raw.lower().startswith('file://'):
			p_str = unquote(urlparse(raw).path)
			if 3 <= len(p_str) and '/' == p_str[0] and ':' == p_str[2]:
				p_str = p_str[1:]
			r: Path | None = Path(p_str).resolve()
		else:
			r = Path(raw).resolve()
	except (OSError, ValueError):
		r = None
	return r
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
# @used-by :func:`_is_fast_path_exempt()`
# @used-by :func:`_ptr_exempt()`
# @used-by tests/221–240/229.py::T229::t5
def _fast_turns_dir(raw_root: str) -> Path | None:
	r: Path | None = None
	if raw_root and (not os.environ.get('HARNESS_PATHS_FILE', '').strip()) and (not os.environ.get('HARNESS_EXECUTION_RECEIPTS_DIR', '').strip()) and None is not (root := _fast_path_from_raw(raw_root)):
		# 2027-01-02
		# "Route check_post_tool_delta fast-path turns and pointers to V3 contours":
		# https://github.com/dmitry-ai/harness/issues/1709
		sent, ov3, t3 = (root / 'ꘖ/Ⰿ/♕/.v3-layout.json', root / 'ꘖ/Ⰿ/♕/paths.json', root / 'ꘖ/Ⰿ/♕/turns')
		if sent.exists() or _fast_is_link(sent):
			ov_ok = ((not ov3.exists()) and (not _fast_is_link(ov3))) or _v3_overlay_safe(ov3)
			if sent.is_file() and t3.is_dir() and ov_ok and (not any((_fast_is_link(seg) for seg in (root / 'ꘖ', root / 'ꘖ/Ⰿ', root / 'ꘖ/Ⰿ/♕', sent, t3)))):
				r = t3
		else:
			t_dir = root / 'ꘖ/data/turns'
			dual = (root / '_/ꘖ').exists() or (root / '_/ꙮ').exists() or ((root / '_').is_dir() and (root / 'code').is_dir())
			has_ov = any(((root / rel).exists() or _fast_is_link(root / rel) for rel in _OVERLAY_RELS))
			if t_dir.is_dir() and (not dual) and (not has_ov) and (not any((_fast_is_link(seg) for seg in (root / 'ꘖ', root / 'ꘖ/data', t_dir)))):
				r = t_dir
	return r
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
# @used-by :func:`_ptr_exempt()`
def _is_active_override(t_dir: Path, cid_low: str, safe_cid: str) -> bool:
	return any((isinstance((doc := _read_json_dict(t_dir / f'{safe_cid}-{kind}.json')), dict) and 1 == doc.get('schema_version') and str(doc.get('conversation_id') or '').strip().lower() == cid_low and 'active' == doc.get('status') for kind in ('emergency', 'freestyle')))
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
# @used-by :func:`_should_dispatch()`
def _is_fast_path_exempt(payload: dict) -> bool:
	r = any((str(payload.get(k) or '').strip().lower() in _FAST_EXEMPT_ROLES for k in ('agent', 'agent_name', 'role')))
	if not r:
		cid = next((s for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id') if (s := str(payload.get(k) or '').strip())), '')
		ws = payload.get('workspacePaths')
		raw_root = str(payload.get('cwd') or '').strip() or (ws[0].strip() if isinstance(ws, list) and 1 == len(ws) and isinstance(ws[0], str) else '')
		cid_low = cid.lower()
		safe_cid = ''.join((ch if ch.isalnum() or ch in '_.-' else '_' for ch in cid_low)).strip('_')
		if safe_cid and safe_cid not in ('.', '..') and None is not (t_dir := _fast_turns_dir(raw_root)):
			r = _ptr_exempt(t_dir, cid_low, safe_cid)
	return r
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
# @used-by :func:`_is_fast_path_exempt()`
def _ptr_exempt(t_dir: Path, cid_low: str, safe_cid: str) -> bool:
	r = False
	# 2027-01-02
	# "Route check_post_tool_delta fast-path turns and pointers to V3 contours":
	# https://github.com/dmitry-ai/harness/issues/1709
	v3_ptr = (t_dir.parents[2] / '♺/active-turns' / f'{safe_cid}.json') if 3 <= len(t_dir.parents) and '♕' == t_dir.parent.name and 'Ⰿ' == t_dir.parents[1].name and 'ꘖ' == t_dir.parents[2].name else None
	ptr = (_read_json_dict(v3_ptr) if None is not v3_ptr else None) or _read_json_dict(t_dir / f'{safe_cid}-active-context.json')
	if isinstance(ptr, dict):
		if any((str(ptr.get(k) or '').strip().lower() in _FAST_EXEMPT_ROLES for k in ('agent', 'agent_name', 'role'))):
			r = True
		elif 'primary' == str(ptr.get('role') or '').strip().lower() and (not str(ptr.get('parent_cid') or '').strip()) and str(ptr.get('agent') or '').strip().lower() not in _NON_PRIMARY_ROLES:
			ho_dir = _fast_turns_dir(str(ptr.get('handoff_target_root') or '').strip())
			r = _is_active_override(t_dir, cid_low, safe_cid) or (None is not ho_dir and _is_active_override(ho_dir, cid_low, safe_cid))
	return r
# 2026-12-31
# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
# https://github.com/dmitry-ai/harness/issues/1546
# @used-by :func:`_is_active_override()`
# @used-by :func:`_ptr_exempt()`
# @used-by :func:`_v3_overlay_safe()`
def _read_json_dict(path: Path) -> dict | None:
	r: dict | None = None
	if path.is_file() and (not _fast_is_link(path)):
		try:
			parsed = json.loads(path.read_bytes().decode('utf-8'))
			r = parsed if isinstance(parsed, dict) else None
		except (OSError, UnicodeDecodeError, ValueError):
			r = None
	return r
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :func:`evaluate_post_tool_payload()`
# @used-by tests/101–120/111.py::T111::t13
# @used-by tests/101–120/111.py::T111::t4
# @used-by tests/221–240/229.py::T229::t5
def _should_dispatch(payload: object) -> bool:
	r = False
	if isinstance(payload, dict) and isinstance(tc := payload.get('toolCall'), dict) and str(tc.get('name') or '').strip() in _SHELL_TOOLS:
		tcid = str(tc.get('id') or '').strip()
		# 2026-12-31
		# "Short-circuit read-only shell commands in PostToolDelta and PreTool snapshots":
		# https://github.com/dmitry-ai/harness/issues/1546
		r = (bool(tcid) or int is type(payload.get('stepIdx'))) and (not _is_fast_path_exempt(payload))
	return r
# 2027-01-02
# "Route check_post_tool_delta fast-path turns and pointers to V3 contours":
# https://github.com/dmitry-ai/harness/issues/1709
# @used-by :func:`_fast_turns_dir()`
def _v3_overlay_safe(ov_p: Path) -> bool:
	ov = _read_json_dict(ov_p) if not _fast_is_link(ov_p.parent) else None
	p_v, v_v = (ov.get('paths'), ov.get('variables')) if isinstance(ov, dict) else (None, None)
	return isinstance(ov, dict) and False is not ov.get('tracked') and (not ov.get('extends')) and ('profile' not in ov or ov.get('profile') in _SAFE_V3_PROFILES) and (None is p_v or (isinstance(p_v, dict) and (not _REDIRECTING_PATH_KEYS.intersection(p_v)))) and (None is v_v or (isinstance(v_v, dict) and (not _REDIRECTING_VAR_KEYS.intersection(v_v))))
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :func:`main()`
# @used-by tests/101–120/111.py::T111::t13
# @used-by tests/101–120/111.py::T111::t4
# @used-by tests/221–240/229.py
# @used-by tests/221–240/229.py::T229::t3
def evaluate_post_tool_payload(payload: object) -> dict:
	if _should_dispatch(payload):
		_ensure_scripts_on_path()
		from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
		PostToolDeltaHook.evaluate(payload)
	else:
		# 2026-12-31
		# "Clean stray Windows nul files in PostToolDeltaHook":
		# https://github.com/dmitry-ai/harness/issues/1556
		_ensure_scripts_on_path()
		import post_tool_nul_cleanup
		post_tool_nul_cleanup.clean_payload_stray_nul(payload)
	return {}
# 2026-12-28
# "Wire Antigravity PostToolUse Git-delta hook producer":
# https://github.com/dmitry-ai/harness/issues/1162
# @used-by :mod:`check_post_tool_delta`
# @used-by tests/101–120/111.py::T111::t3
def main() -> None:
	try:
		raw = sys.stdin.read()
		if raw.strip():
			evaluate_post_tool_payload(json.loads(raw))
	except Exception:
		pass
	sys.stdout.write('{}')
if '__main__' == __name__:
	main()