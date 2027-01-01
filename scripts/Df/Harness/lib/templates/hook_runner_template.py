# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from Df.Harness.lib.templates.runner_common import _exec_release_script, _run_from_snapshot
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
from Df.Harness.lib.templates.watchdog_analytical import _is_unrestricted_tool_safe, _is_unrestricted_turn_active, _wd_record_emergency_fast_path
from Df.Harness.lib.templates.watchdog_routing import _is_mutating_emergency_tool, _watchdog_seconds
import json
import os
import sys
import time
FALLBACK_PRIMARY = ''
RUNTIME_STORE = ''
TIMING_BACKUP_FILENAME = ''
TIMING_DIAGNOSTIC_DECISIONS: tuple[str, ...] = ()
TIMING_LOG_FILENAME = ''
TIMING_MAX_BYTES = 0
TIMING_MAX_DIAGNOSTIC_CHARS = 0
TIMING_OPTIONAL_DIAGNOSTIC_FIELDS: tuple[str, ...] = ()
TIMING_SCHEMA_FIELDS: tuple[str, ...] = ()
# __HARNESS_SECTION_DISCOVERY__
V2_RELS = ('Ⰿ/≻/♕/⛯', 'Artifacts/≻/Deliverables/⛯', 'code')
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_load_manifest_primaries()`
def _add_inherited_manifest(cfg_dir: Path, item: object, cands: list[Path]) -> None:
	raw_p = item.get('path') if isinstance(item, dict) else None
	if isinstance(raw_p, str) and raw_p.strip():
		inh = (cfg_dir / raw_p).resolve() if not Path(raw_p).is_absolute() else Path(raw_p).resolve()
		if 3 <= len(inh.parts) and ('platforms', 'antigravity') == inh.parts[-3:-1]:
			cands.extend(_expand_variants(inh.parents[2]))
		if inh.is_file():
			sub = json.loads(inh.read_text(encoding='utf-8-sig'))
			_add_manifest_entries(inh.parent, (sub.get('entries') or []) if isinstance(sub, dict) else [], cands)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_add_inherited_manifest()`
# @used-by :func:`_load_manifest_primaries()`
def _add_manifest_entries(base_dir: Path, entries: list, cands: list[Path]) -> None:
	for ent in entries:
		ep = ent.get('path') if isinstance(ent, dict) else None
		if isinstance(ep, str) and ep.strip():
			rp = (base_dir / ep).resolve() if not Path(ep).is_absolute() else Path(ep).resolve()
			cands.extend(_expand_variants(rp.parent))
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_run_live_hook()`
# @used-by tests/161–180/179.py::T179::t8
def _discover_primaries() -> list[Path]:
	cands = _load_manifest_primaries(Path(__file__).resolve().parent)
	cands.extend(_expand_variants(Path(FALLBACK_PRIMARY)))
	seen: set[str] = set()
	out: list[Path] = []
	for c in cands:
		k = str(c).lower()
		if k not in seen:
			seen.add(k)
			out.append(c)
	return out
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_add_inherited_manifest()`
# @used-by :func:`_add_manifest_entries()`
# @used-by :func:`_discover_primaries()`
def _expand_variants(cand: Path) -> list[Path]:
	out = [cand]
	if cand.parts[-4:] in (('Ⰿ', '≻', '♕', '⛯'), ('Artifacts', '≻', 'Deliverables', '⛯')):
		out.extend((cand.parents[3] / rel for rel in V2_RELS))
	elif 'code' == cand.name:
		out.extend((cand.parent / rel for rel in V2_RELS))
	return out
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_discover_primaries()`
def _load_manifest_primaries(cfg_dir: Path) -> list[Path]:
	cands: list[Path] = []
	rules_manifest = cfg_dir / 'rules.json'
	if rules_manifest.is_file():
		try:
			data = json.loads(rules_manifest.read_text(encoding='utf-8-sig'))
			if isinstance(data, dict):
				for item in data.get('inherits') or []:
					_add_inherited_manifest(cfg_dir, item, cands)
				_add_manifest_entries(cfg_dir, data.get('entries') or [], cands)
		except (OSError, ValueError):
			pass
	return cands
# __HARNESS_SECTION_TIMING__
_EVENT_BY_SCRIPT = {'check_markdown_slop.py': 'PreToolUse', 'check_post_tool_delta.py': 'PostToolUse', 'check_pre_invocation.py': 'PreInvocation', 'check_rules_and_server_gate.py': 'PreToolUse', 'check_stop_gate.py': 'Stop'}
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_run_live_hook()`
# @used-by :func:`_run_snapshot_or_live()`
# @used-by :func:`_try_unrestricted_fast_path()`
# @used-by tests/161–180/179.py::T179::t9
def _append_hook_timing(store: Path, script_name: str, payload: dict, overrides: dict | None=None) -> None:
	try:
		store.mkdir(parents=True, exist_ok=True)
		lp = store / TIMING_LOG_FILENAME
		ov = overrides if isinstance(overrides, dict) else {}
		ts = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
		decision = ov.get('decision') or _extract_timing_decision(str(payload.get('out') or ''), int(payload.get('rc') or 0))
		vals = (ts, script_name, _EVENT_BY_SCRIPT.get(script_name, 'Hook'), _extract_timing_cid(str(payload.get('raw_stdin') or '')), round(max(0.0, float(payload.get('elapsed_ms') or 0.0)), 3), decision, str(payload.get('snapshot_sha') or ''))
		rec = dict(zip(TIMING_SCHEMA_FIELDS, vals))
		if decision in TIMING_DIAGNOSTIC_DECISIONS:
			_attach_timing_diag(rec, payload, ov.get('detail'))
		# 2026-12-31
		# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
		# https://github.com/dmitry-ai/harness/issues/1438
		bak = (store / TIMING_BACKUP_FILENAME) if TIMING_BACKUP_FILENAME else None
		_write_timing_bytes(lp, (json.dumps(rec, ensure_ascii=True, separators=(',', ':')) + '\n').encode('utf-8'), bak)
	except Exception:
		pass
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_append_hook_timing()`
def _attach_timing_diag(rec: dict, payload: dict, detail_override: str | None) -> None:
	diag = {'cwd': _extract_timing_cwd(str(payload.get('raw_stdin') or '')), 'detail': _extract_timing_detail(str(payload.get('out') or ''), int(payload.get('rc') or 0), detail_override)}
	for key in TIMING_OPTIONAL_DIAGNOSTIC_FIELDS:
		raw_v = diag.get(key)
		norm = str(raw_v).strip()[:TIMING_MAX_DIAGNOSTIC_CHARS] if None is not raw_v else ''
		if norm:
			rec[key] = norm
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_extract_timing_detail()`
def _detail_from_obj(obj: dict) -> str:
	steps = obj.get('injectSteps') if isinstance(obj.get('injectSteps'), list) else ()
	msg = next((str(st['errorMessage'].get('userMessage') or '').strip() for st in steps if isinstance(st, dict) and isinstance(st.get('errorMessage'), dict) and str(st['errorMessage'].get('userMessage') or '').strip()), '')
	return msg or str(obj.get('reason') or '').strip()
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_append_hook_timing()`
def _extract_timing_cid(raw_stdin: str) -> str | None:
	r = None
	try:
		data = json.loads(raw_stdin) if raw_stdin.strip() else {}
	except ValueError:
		data = {}
	if isinstance(data, dict):
		raw_cid = str(data.get('conversationId') or data.get('sessionId') or '').strip().lower()
		if raw_cid:
			r = raw_cid
		elif (tp := str(data.get('transcriptPath') or '').strip()):
			pts = Path(tp).parts
			r = next((pts[i + 1].lower() for i, seg in enumerate(pts) if 'brain' == seg.lower() and i + 1 < len(pts) and 36 == len(pts[i + 1]) and 4 == pts[i + 1].count('-')), None)
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_attach_timing_diag()`
def _extract_timing_cwd(raw_stdin: str) -> str:
	r = ''
	try:
		data = json.loads(raw_stdin) if raw_stdin.strip() else {}
	except ValueError:
		data = {}
	if isinstance(data, dict):
		r = str(data.get('cwd') or '').strip()
		if not r and isinstance(data.get('workspacePaths'), list):
			r = next((str(x).strip() for x in data['workspacePaths'] if isinstance(x, str) and x.strip()), '')
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_append_hook_timing()`
def _extract_timing_decision(out: str, rc: int) -> str:
	r = 'allow' if 0 == rc else 'error'
	try:
		obj = json.loads(out) if out.strip() else None
	except ValueError:
		obj = None
	if isinstance(obj, dict):
		dec = obj.get('decision')
		if isinstance(dec, str) and dec.strip():
			r = dec.strip()
		elif 'terminate' == obj.get('terminationBehavior'):
			r = 'terminate'
		elif obj.get('injectSteps'):
			r = 'inject'
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_attach_timing_diag()`
def _extract_timing_detail(out: str, rc: int, detail_override: str | None) -> str:
	r = str(detail_override).strip() if None is not detail_override else ''
	if not r:
		try:
			obj = json.loads(out) if out.strip() else None
		except ValueError:
			obj = None
		if isinstance(obj, dict):
			r = _detail_from_obj(obj)
		elif out.strip():
			r = out.strip()
		if not r:
			r = f'rc={rc}'
	return r
# 2026-12-31
# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
# https://github.com/dmitry-ai/harness/issues/1438
# @used-by :func:`_write_timing_locked()`
def _fsync_if_durable(fd: int, path: Path) -> None:
	skip = False
	if '1' == os.environ.get('HARNESS_TEST_NO_FSYNC'):
		import tempfile
		try:
			skip = path.resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except OSError:
			skip = False
	if not skip:
		os.fsync(fd)
# 2026-12-31
# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
# https://github.com/dmitry-ai/harness/issues/1438
# @used-by :func:`_write_timing_bytes()`
def _lock_timing_fd(fd: int) -> bool:
	r, deadline, delay = (False, time.monotonic() + 2.0, 0.002)
	while True:
		try:
			if 'nt' == os.name:
				import msvcrt
				os.lseek(fd, 0, os.SEEK_SET)
				msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
			else:
				import fcntl
				fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
			r = True
			break
		except OSError:
			if deadline <= time.monotonic():
				break
			time.sleep(delay)
			delay = min(0.05, delay * 1.5)
	return r
# 2026-12-31
# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
# https://github.com/dmitry-ai/harness/issues/1438
# @used-by :func:`_write_timing_bytes()`
def _rotate_timing_locked(lp: Path, backup_path: Path | None) -> None:
	if None is not backup_path and lp.is_file() and 0 < TIMING_MAX_BYTES <= lp.stat().st_size:
		for idx in range(6):
			try:
				os.replace(lp, backup_path)
				break
			except PermissionError:
				if 5 > idx:
					time.sleep(0.005 * (idx + 1))
			except OSError:
				break
# 2026-12-31
# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
# https://github.com/dmitry-ai/harness/issues/1438
# @used-by :func:`_write_timing_locked()`
def _truncate_nul_tail(fd: int) -> bool:
	size = os.fstat(fd).st_size
	end, tail_nl = (size, True)
	while 0 < end:
		start = max(0, end - 8192)
		os.lseek(fd, start, os.SEEK_SET)
		trimmed = os.read(fd, end - start).rstrip(b'\x00')
		if trimmed:
			end, tail_nl = (start + len(trimmed), b'\n' == trimmed[-1:])
			break
		end = start
	if end < size:
		os.ftruncate(fd, end)
	return True if 0 == end else tail_nl
# 2026-12-31
# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
# https://github.com/dmitry-ai/harness/issues/1438
# @used-by :func:`_write_timing_bytes()`
def _unlock_timing_fd(fd: int) -> None:
	if 'nt' == os.name:
		import msvcrt
		os.lseek(fd, 0, os.SEEK_SET)
		msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
	else:
		import fcntl
		fcntl.flock(fd, fcntl.LOCK_UN)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_append_hook_timing()`
# @used-by tests/161–180/179.py::T179::t14
# @used-by tests/161–180/179.py::T179::t15
def _write_timing_bytes(lp: Path, line: bytes, backup_path: Path | None=None) -> None:
	# 2026-12-31
	# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
	# https://github.com/dmitry-ai/harness/issues/1438
	flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_BINARY', 0)
	lfd = os.open(f'{lp}.lock', flags, 0o666)
	try:
		if _lock_timing_fd(lfd):
			try:
				_rotate_timing_locked(lp, backup_path)
				_write_timing_locked(lp, line)
			finally:
				_unlock_timing_fd(lfd)
	finally:
		os.close(lfd)
# 2026-12-31
# "Enforce sidecar-locked crash-durable timing writes in hook_runner_template":
# https://github.com/dmitry-ai/harness/issues/1438
# @used-by :func:`_write_timing_bytes()`
def _write_timing_locked(lp: Path, line: bytes) -> None:
	flags = os.O_RDWR | os.O_CREAT | getattr(os, 'O_BINARY', 0)
	fd = os.open(str(lp), flags, 0o666)
	try:
		payload = line if _truncate_nul_tail(fd) else (b'\n' + line)
		os.lseek(fd, 0, os.SEEK_END)
		view = memoryview(payload)
		while view:
			view = view[os.write(fd, view):]
		_fsync_if_durable(fd, lp)
	finally:
		os.close(fd)
# __HARNESS_SECTION_MAIN__
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`_try_unrestricted_fast_path()`
def _parse_fast_tool(raw_stdin: str) -> tuple[dict | None, str, dict, tuple[str, str]]:
	try:
		data = json.loads(raw_stdin) if raw_stdin.strip() else None
	except ValueError:
		data = None
	tc = data.get('toolCall') if isinstance(data, dict) and isinstance(data.get('toolCall'), dict) else None
	tname = str(tc.get('name') or '').strip() if None is not tc else ''
	targs = tc.get('args') if None is not tc and isinstance(tc.get('args'), dict) else {}
	raw_p = str(targs.get('Path') or targs.get('TargetFile') or targs.get('AbsolutePath') or targs.get('filePath') or targs.get('file_path') or targs.get('path') or '')
	raw_c = str(targs.get('CommandLine') or targs.get('command') or targs.get('cmd') or '')
	return (data, tname, targs, (raw_p, raw_c))
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_run_snapshot_or_live()`
def _run_live_hook(script_name: str, extra_argv: list[str], raw_stdin: str, ctx: tuple[Path, float]) -> int | None:
	store, t0 = ctx
	r: int | None = None
	for prim in _discover_primaries():
		if (prim / 'scripts' / script_name).is_file():
			out, lrc = _exec_release_script(prim, script_name, extra_argv, {'capture_stdout': True, 'raw_stdin': raw_stdin})
			if out:
				sys.stdout.write(out)
			_append_hook_timing(store, script_name, {'elapsed_ms': (time.perf_counter() - t0) * 1000.0, 'out': out, 'raw_stdin': raw_stdin, 'rc': lrc, 'snapshot_sha': 'live'})
			r = lrc
			break
	return r
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`main()`
def _run_snapshot_or_live(script_name: str, extra_argv: list[str], raw_stdin: str, ctx: tuple[Path, float]) -> int:
	store, t0 = ctx
	meta: dict = {}
	handled, rc = _run_from_snapshot(store, script_name, extra_argv, {'capture_stdout': True, 'meta': meta, 'raw_stdin': raw_stdin, 't0': t0, 'watchdog_s': _watchdog_seconds(script_name)})
	if handled:
		_append_hook_timing(store, script_name, {'elapsed_ms': (time.perf_counter() - t0) * 1000.0, 'out': str(meta.get('out') or ''), 'raw_stdin': raw_stdin, 'rc': rc, 'snapshot_sha': str(meta.get('sha') or '')})
		r = rc
	else:
		live_rc = _run_live_hook(script_name, extra_argv, raw_stdin, ctx)
		if None is live_rc:
			sys.stderr.write(f'Harness hook script not found: {script_name}\n')
			r = 2
		else:
			r = live_rc
	return r
# 2026-12-31
# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
# https://github.com/dmitry-ai/harness/issues/1479
# @used-by :func:`main()`
def _try_unrestricted_fast_path(script_name: str, raw_stdin: str, ctx: tuple[Path, float]) -> int | None:
	r: int | None = None
	if script_name in ('check_markdown_slop.py', 'check_rules_and_server_gate.py') and raw_stdin.strip():
		data, tname, targs, raw_pc = _parse_fast_tool(raw_stdin)
		mode, eff, owner = _is_unrestricted_turn_active(data)
		if None is not mode and _is_unrestricted_tool_safe(tname, targs, raw_pc, mode):
			# 2027-01-01
			# "Record PRETOOL-MUTATION-BYPASS on mutating Emergency calls in watchdog templates":
			# https://github.com/dmitry-ai/harness/issues/1643
			if 'emergency' == mode and None is not eff and owner and _is_mutating_emergency_tool(tname, raw_pc):
				_wd_record_emergency_fast_path(eff, owner)
			out = '{"decision":"allow"}\n'
			sys.stdout.write(out)
			_append_hook_timing(ctx[0], script_name, {'elapsed_ms': (time.perf_counter() - ctx[1]) * 1000.0, 'out': out, 'raw_stdin': raw_stdin, 'rc': 0, 'snapshot_sha': f'fast-{mode}'})
			r = 0
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :mod:`Df.Harness.lib.templates.hook_runner_template`
# @used-by tests/161–180/179.py::T179::t10
# @used-by tests/161–180/179.py::T179::t17
def main() -> None:
	t0 = time.perf_counter()
	if 2 > len(sys.argv):
		raise SystemExit(2)
	script_name, extra_argv = (Path(sys.argv[1]).name, list(sys.argv[2:]))
	raw_stdin = '' if sys.stdin.isatty() else sys.stdin.read()
	store = Path(os.environ.get('HARNESS_RUNTIME_STORE') or RUNTIME_STORE)
	# 2026-12-31
	# "Add unrestricted freestyle and emergency fast-path to hook runner templates":
	# https://github.com/dmitry-ai/harness/issues/1479
	fast_rc = _try_unrestricted_fast_path(script_name, raw_stdin, (store, t0))
	exit_rc = fast_rc if None is not fast_rc else _run_snapshot_or_live(script_name, extra_argv, raw_stdin, (store, t0))
	if 0 != exit_rc:
		raise SystemExit(exit_rc)
if '__main__' == __name__:
	main()