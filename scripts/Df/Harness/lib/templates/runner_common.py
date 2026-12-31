# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
from __future__ import annotations
from Df.Harness.lib.templates.watchdog_routing import _watchdog_timeout_response
# __HARNESS_TEMPLATE_IMPORTS__
from datetime import datetime, timezone
from pathlib import Path
import io
import json
import os
import runpy
import sys
import threading
import time
# __HARNESS_TEMPLATE_BODY__
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.git_main.main()`
# @used-by :func:`Df.Harness.lib.templates.hook_runner_template._run_live_hook()`
# @used-by :func:`_exec_release_watchdog()`
# @used-by :func:`_exec_with_fallback()`
def _exec_release_script(release_dir: Path, script_name: str, extra_argv: list[str], opts: dict) -> tuple[str, int]:
	script_path = (release_dir / 'scripts' / script_name).resolve()
	if not script_path.is_file():
		raise FileNotFoundError(f'Missing snapshot script: {script_path}')
	return _run_release_path(script_path, extra_argv, str(opts.get('raw_stdin') or ''), bool(opts.get('capture_stdout')))
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_exec_with_fallback()`
def _exec_release_watchdog(store: Path, shas: tuple[str, str], req: dict, timeout_s: float) -> tuple[str, int]:
	orig_out, orig_err = (sys.stdout, sys.stderr)
	done, box = (threading.Event(), {'exc': None, 'result': ('', 0)})
	# 2026-12-30
	# "Extract runtime watchdog and launcher templates into native modules":
	# https://github.com/dmitry-ai/harness/issues/1384
	# @used-by :func:`_exec_release_watchdog()`
	def _worker() -> None:
		try:
			box['result'] = _exec_release_script(store / 'releases' / shas[0], req['script'], req['argv'], {'capture_stdout': True, 'raw_stdin': req['stdin']})
		except Exception as exc:
			box['exc'] = exc
		finally:
			done.set()
	threading.Thread(target=_worker, daemon=True).start()
	if not done.wait(timeout_s):
		_timeout_fallback_exit(store, shas, {**req, 'timeout_s': timeout_s}, (orig_out, orig_err))
	if None is not box['exc']:
		raise box['exc']
	return box['result']
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_run_from_snapshot()`
def _exec_with_fallback(store: Path, shas: tuple[str, str], req: dict, opts: dict) -> tuple[str, int, str]:
	cur_sha, prev_sha = shas
	cap, wd_s = (bool(opts.get('capture_stdout')), opts.get('watchdog_s'))
	used_sha = cur_sha
	try:
		if cap and None is not wd_s and 0.0 < wd_s:
			out, rc = _exec_release_watchdog(store, shas, req, wd_s)
		else:
			out, rc = _exec_release_script(store / 'releases' / cur_sha, req['script'], req['argv'], {'capture_stdout': cap, 'raw_stdin': req['stdin']})
	except Exception as exc:
		if prev_sha and prev_sha != cur_sha:
			_log_fallback(store, req['script'], shas, (exc, None))
			used_sha = prev_sha
			out, rc = _exec_release_script(store / 'releases' / prev_sha, req['script'], req['argv'], {'capture_stdout': cap, 'raw_stdin': req['stdin']})
		else:
			raise
	return (out, rc, used_sha)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_run_release_path()`
def _exit_code_from_system_exit(code: object) -> int:
	return 0 if None is code else (code if isinstance(code, int) else 1)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_exec_with_fallback()`
# @used-by :func:`_timeout_fallback_exit()`
def _log_fallback(store: Path, script_name: str, shas: tuple[str, str], err_info: tuple[BaseException, object]) -> None:
	exc, err_stream = err_info
	ts = datetime.now(timezone.utc).isoformat()
	line = f'{ts} fallback script={script_name} current={shas[0]} previous={shas[1]} error={type(exc).__name__}: {exc}\n'
	out_err = sys.stderr if None is err_stream else err_stream
	out_err.write(line)
	out_err.flush()
	try:
		store.mkdir(parents=True, exist_ok=True)
		with (store / 'fallback.log').open('a', encoding='utf-8') as fh:
			fh.write(line)
	except OSError:
		pass
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_run_release_path()`
def _purge_loaded(before_keys: set[str], script_stem: str) -> None:
	for mod_name in list(sys.modules):
		if mod_name not in before_keys or 'agent_tools' == mod_name or mod_name.startswith('agent_tools.') or mod_name == script_stem:
			sys.modules.pop(mod_name, None)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_run_from_snapshot()`
def _read_snapshot_shas(store: Path) -> tuple[str, str]:
	ptr_file = store / 'current.json'
	r = ('', '')
	if '1' != os.environ.get('HARNESS_DEV_LIVE_HOOKS') and ptr_file.is_file():
		try:
			ptr = json.loads(ptr_file.read_text(encoding='utf-8-sig'))
			if isinstance(ptr, dict):
				r = (str(ptr.get('current') or '').strip(), str(ptr.get('previous') or '').strip())
		except (OSError, ValueError):
			r = ('', '')
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`Df.Harness.lib.templates.git_main.main()`
# @used-by :func:`Df.Harness.lib.templates.hook_runner_template._run_snapshot_or_live()`
# @used-by tests/161–180/179.py::T179::t6
# @used-by tests/201–220/212.py::T212::t2
def _run_from_snapshot(store: Path, script_name: str, extra_argv: list[str], opts: dict) -> tuple[bool, int]:
	cur_sha, prev_sha = _read_snapshot_shas(store)
	r = (False, 0)
	if cur_sha:
		req = {'argv': extra_argv, 'script': script_name, 'stdin': str(opts.get('raw_stdin') or ''), 't0': opts.get('t0')}
		out, rc, used_sha = _exec_with_fallback(store, (cur_sha, prev_sha), req, opts)
		if None is not (meta := opts.get('meta')):
			meta['out'], meta['sha'] = (out, used_sha)
		if out:
			sys.stdout.write(out)
		r = (True, rc)
	return r
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_exec_release_script()`
# @used-by tests/201–220/212.py::T212::t1
def _run_release_path(script_path: Path, extra_argv: list[str], raw_stdin: str, capture_stdout: bool) -> tuple[str, int]:
	# 2026-12-31
	# "Set GIT_OPTIONAL_LOCKS default in runner_common template":
	# https://github.com/dmitry-ai/harness/issues/1501
	os.environ.setdefault('GIT_OPTIONAL_LOCKS', '0')
	scripts_dir, before_keys, buf, rc = (str(script_path.parent), set(sys.modules), io.StringIO() if capture_stdout else None, 0)
	orig_path, orig_argv, orig_in, orig_out = (list(sys.path), list(sys.argv), sys.stdin, sys.stdout)
	_purge_loaded(before_keys, script_path.stem)
	sys.path, sys.argv, sys.stdin = ([scripts_dir, *[p for p in orig_path if p != scripts_dir]], [str(script_path), *extra_argv], io.StringIO(raw_stdin))
	if None is not buf:
		sys.stdout = buf
	try:
		runpy.run_path(str(script_path), run_name='__main__')
	except SystemExit as se:
		rc = _exit_code_from_system_exit(se.code)
	except BaseException:
		_purge_loaded(before_keys, script_path.stem)
		raise
	finally:
		sys.path, sys.argv, sys.stdin, sys.stdout = (orig_path, orig_argv, orig_in, orig_out)
	return (buf.getvalue() if None is not buf else '', rc)
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# @used-by :func:`_exec_release_watchdog()`
# @used-by tests/161–180/179.py::T179::t7
def _timeout_fallback_exit(store: Path, shas: tuple[str, str], req: dict, streams: tuple) -> None:
	orig_out, orig_err = streams
	timeout_msg = f"Hook watchdog timeout after {req['timeout_s']:g}s"
	out_s, exit_rc, dec_ov = _watchdog_timeout_response(req['script'], req['stdin'])
	_log_fallback(store, req['script'], shas, (TimeoutError(timeout_msg), orig_err))
	append_fn = globals().get('_append_hook_timing')
	if callable(append_fn) and None is not req.get('t0'):
		append_fn(store, req['script'], {'elapsed_ms': (time.perf_counter() - req['t0']) * 1000.0, 'out': out_s, 'raw_stdin': req['stdin'], 'rc': exit_rc, 'snapshot_sha': shas[0]}, {'decision': dec_ov, 'detail': timeout_msg})
	if out_s:
		orig_out.write(out_s)
	orig_out.flush()
	orig_err.flush()
	os._exit(exit_rc)