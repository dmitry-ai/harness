# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
import faulthandler
import importlib
import importlib.util
import json
import os
import statistics
import sys
import threading
import time
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_verify_table_policy_branches()`
def _apply_table_policy(grant: Mapping[str, Any], policy_doc: Mapping[str, Any], *, import_fn: Callable=importlib.import_module) -> None:
	tdir, cid, tk = (Path(grant['turns_dir']), str(grant['cid']), str(grant['turn_key']))
	state_f = tdir / f'{tk}.json'
	state_f.write_text(json.dumps({'aspect_policy': dict(policy_doc), 'conversation_id': cid, 'key': tk, 'native_start_step': 0, 'native_turn_id': f'ag-{cid}-0', 'status': 'open'}), encoding='utf-8')
	st = state_f.stat()
	ptr_cls = import_fn('Df.Harness.Gate.ActiveTurnPointer').ActiveTurnPointer
	proj_cls = import_fn('Df.Harness.Policy.ActivePolicyProjection').ActivePolicyProjection
	ptr_cls.write(tdir, cid, {'backend': str(Path(grant['backend']).resolve()), 'canon_root': str(Path(grant['repo']).resolve()), 'conversation_id': cid, 'native_start_step': 0, 'role': 'primary', 'schema_version': 1, 'state_sig': [st.st_mtime_ns, st.st_size], 't_path': str(Path(grant['tx']).resolve()), 'turn_id': f'ag-{cid}-0', 'turn_key': tk, 'turns_dir': str(tdir.resolve())})
	proj_cls.sync(tdir, cid, tk, policy_doc)
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_large_spec()`
def _execute_large_body(sdir: Path, spec: Mapping[str, Any], ctx: tuple[dict[str, Any], tuple[Path | str, ...], tuple[Callable | None, list[int]]], fn: Callable) -> dict[str, Any]:
	tx, runs, step = (Path(spec['transcript']), int(spec['runs']), int(spec['next_step']))
	metrics = {'cold_code_opens': 0, 'compactor_rescans': 0, 'index_bytes_written': 0, 'scratch_opens': 0, 'subprocesses': 0, 'table_md_opens': 0}
	hang_tm, samples = (_start_hang_guard(float(spec['budget']['hang_timeout_seconds']), 'Large-transcript PreToolUse canary'), [])
	try:
		pol_ok, m_deny = _verify_table_policy_branches(sdir, spec, ctx, fn)
		_merge_step(metrics, m_deny, 'table_md_opens')
		metrics['cold_code_opens'] = max(metrics['cold_code_opens'], m_deny['tx_opens'])
		fn(spec['code_payload'])
		for _ in range(runs):
			step = _run_large_iteration(spec, tx, step, (ctx[0], ctx[1], ctx[2], fn, pol_ok, metrics, samples))
	finally:
		hang_tm.cancel()
	if pol_ok and 0 < metrics['table_md_opens']:
		raise RuntimeError(f"PreToolUse canary table_pay opened transcript {metrics['table_md_opens']} time(s)")
	return {**metrics, 'median_seconds': round(statistics.median(samples), 4), 'runs': runs, 'table_allow_verified': pol_ok, 'table_deny_verified': pol_ok, 'transcript_bytes': tx.stat().st_size}
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_small_spec()`
def _execute_small_body(spec: Mapping[str, Any], tx: Path, ctx: tuple[dict[str, Any], tuple[Path | str, ...], tuple[Callable | None, list[int]]], fn: Callable) -> dict[str, Any]:
	audit_st, idx_dirs, trace_hooks = ctx
	metrics = {'cold_code_opens': 0, 'compactor_rescans': 0, 'index_bytes_written': 0, 'scratch_opens': 0, 'subprocesses': 0}
	hang_tm, t0 = (_start_hang_guard(float(spec['budget']['hang_timeout_seconds']), 'PreToolUse canary'), time.perf_counter())
	try:
		for pay in spec['scratch_payloads']:
			_merge_step(metrics, measure_step(audit_st, idx_dirs, lambda p=pay: fn(p), trace_hooks)[0], 'scratch_opens', sum_subs=True)
		m_init, _ = measure_step(audit_st, idx_dirs, lambda: fn(spec['code_payloads'][0]), trace_hooks)
		metrics['cold_code_opens'] = max(metrics['cold_code_opens'], m_init['tx_opens'])
		metrics['subprocesses'] += m_init['subprocesses']
		with tx.open('a', encoding='utf-8') as fh:
			fh.write(json.dumps({'step_index': int(spec['next_step']), 'tool_calls': [{'args': {'Path': json.dumps(str(spec['test_file']))}, 'name': 'read_file'}], 'type': 'PLANNER_RESPONSE'}) + '\n')
			fh.write(json.dumps({'content': 'Read ok.', 'step_index': int(spec['next_step']) + 1, 'type': 'GENERIC'}) + '\n')
		_merge_step(metrics, measure_step(audit_st, idx_dirs, lambda: fn(spec['code_payloads'][1]), trace_hooks)[0], 'cold_code_opens', sum_subs=True)
	finally:
		hang_tm.cancel()
	return {**metrics, 'elapsed': round(time.perf_counter() - t0, 4)}
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_record_open_event()`
# @used-by :func:`_record_replace_event()`
def _is_idx_file(norm_path: str) -> bool:
	bn = os.path.basename(norm_path)
	return 'trace-index' in bn and (not bn.endswith('.lock'))
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_large_spec()`
# @used-by :func:`run_small_spec()`
def _load_eval_fn(sdir: Path, mod_name: str) -> Callable | None:
	ep = sdir / 'check_rules_and_server_gate.py'
	r: Callable | None = None
	if ep.is_file():
		sdir_s = str(sdir)
		if sdir_s not in sys.path:
			sys.path.insert(0, sdir_s)
		spec = importlib.util.spec_from_file_location(mod_name, ep)
		if None is not spec and None is not spec.loader:
			mod = importlib.util.module_from_spec(spec)
			spec.loader.exec_module(mod)
			cand = getattr(mod, '_evaluate_payload', None)
			r = cand if callable(cand) else None
	return r
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_execute_large_body()`
# @used-by :func:`_execute_small_body()`
# @used-by :func:`_run_large_iteration()`
def _merge_step(metrics: dict[str, int], step_m: Mapping[str, int], open_key: str, *, sum_subs: bool=False) -> None:
	metrics[open_key] = max(metrics[open_key], step_m['tx_opens'])
	metrics['index_bytes_written'] = max(metrics['index_bytes_written'], step_m['index_bytes_written'])
	metrics['compactor_rescans'] = max(metrics['compactor_rescans'], step_m['compactor_rescans'])
	metrics['subprocesses'] = metrics['subprocesses'] + step_m['subprocesses'] if sum_subs else max(metrics['subprocesses'], step_m['subprocesses'])
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_record_open_event()`
# @used-by :func:`_record_replace_event()`
# @used-by :func:`install_canary_audit()`
def _norm_audit_path(raw: Any) -> str:
	if isinstance(raw, bytes):
		raw = raw.decode('utf-8', 'replace')
	r = ''
	if isinstance(raw, (str, os.PathLike)):
		try:
			r = os.path.normcase(os.path.abspath(os.fspath(raw)))
		except OSError:
			r = ''
	return r
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`install_canary_audit()`
def _record_open_event(st: dict[str, Any], tx_norm: str, args: tuple) -> None:
	np = _norm_audit_path(args[0])
	if np == tx_norm:
		st['tx_opens'] += 1
	elif _is_idx_file(np):
		m = str(args[1] or '')
		fl = args[2] if isinstance(args[2], int) else 0
		if 'w' in m or 'x' in m or (fl & getattr(os, 'O_TRUNC', 0)):
			st['overwritten'].add(np)
		elif 'a' in m or '+' in m or (fl & (getattr(os, 'O_WRONLY', 1) | getattr(os, 'O_RDWR', 2))):
			st['appended'].add(np)
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`install_canary_audit()`
def _record_replace_event(st: dict[str, Any], args: tuple) -> None:
	src, dst = (_norm_audit_path(args[0]), _norm_audit_path(args[1]))
	if _is_idx_file(dst) or _is_idx_file(src):
		try:
			st['replace_bytes'] += os.path.getsize(src)
		except OSError:
			pass
		st['replaced'].update((src, dst))
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_execute_large_body()`
def _run_large_iteration(spec: Mapping[str, Any], tx: Path, step: int, state: tuple) -> int:
	audit_st, idx_dirs, trace_hooks, fn, pol_ok, metrics, samples = state
	with tx.open('a', encoding='utf-8') as fh:
		fh.write(json.dumps({'step_index': step, 'tool_calls': [{'args': {'Path': json.dumps(str(spec['prod_file']))}, 'name': 'read_file'}], 'type': 'PLANNER_RESPONSE'}) + '\n')
		fh.write(json.dumps({'content': 'Read ok.', 'step_index': step + 1, 'type': 'GENERIC'}) + '\n')
	t0 = time.perf_counter()
	m_s, _ = measure_step(audit_st, idx_dirs, lambda: fn(spec['scratch_payload']), trace_hooks)
	m_t, dec_t = measure_step(audit_st, idx_dirs, lambda: fn(spec['table_payload']), trace_hooks)
	if pol_ok and (not isinstance(dec_t, Mapping) or 'allow' != dec_t.get('decision')):
		raise RuntimeError(f'PreToolUse canary table_pay allow branch returned {dec_t!r}')
	m_c, _ = measure_step(audit_st, idx_dirs, lambda: fn(spec['code_payload']), trace_hooks)
	samples.append(time.perf_counter() - t0)
	_merge_step(metrics, m_s, 'scratch_opens')
	_merge_step(metrics, m_t, 'table_md_opens')
	_merge_step(metrics, m_c, 'cold_code_opens')
	metrics['cold_code_opens'] = max(metrics['cold_code_opens'], m_t['tx_opens'])
	metrics['subprocesses'] = max(metrics['subprocesses'], m_s['subprocesses'] + m_t['subprocesses'] + m_c['subprocesses'])
	return step + 2
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`measure_step()`
def _snap_idx_sizes(idx_dirs: Sequence[Path | str]) -> dict[str, int]:
	sz: dict[str, int] = {}
	for d in idx_dirs:
		ds = os.fspath(d)
		if os.path.isdir(ds):
			for fn in os.listdir(ds):
				if 'trace-index' in fn and (not fn.endswith('.lock')):
					p = os.path.normcase(os.path.abspath(os.path.join(ds, fn)))
					try:
						sz[p] = os.path.getsize(p)
					except OSError:
						pass
	return sz
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_execute_large_body()`
# @used-by :func:`_execute_small_body()`
def _start_hang_guard(hang_s: float, label: str) -> threading.Timer:
	# @used-by :func:`_start_hang_guard()`
	def _on_hang() -> None:
		faulthandler.dump_traceback(sys.stderr)
		sys.stderr.write(f'\n{label} exceeded in-probe hang watchdog ({hang_s:g}s)\n')
		sys.stderr.flush()
		os._exit(1)
	tm = threading.Timer(hang_s, _on_hang)
	tm.daemon = True
	tm.start()
	return tm
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`measure_step()`
def _step_written_bytes(st: Mapping[str, Any], pre: Mapping[str, int]) -> int:
	written = int(st['replace_bytes'])
	for np in st['overwritten']:
		if np not in st['replaced'] and os.path.isfile(np):
			try:
				written += os.path.getsize(np)
			except OSError:
				pass
	for np in st['appended']:
		if np not in st['overwritten'] and np not in st['replaced'] and os.path.isfile(np):
			try:
				written += max(0, os.path.getsize(np) - pre.get(np, 0))
			except OSError:
				pass
	return written
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_execute_large_body()`
def _verify_table_policy_branches(sdir: Path, spec: Mapping[str, Any], ctx: tuple[dict[str, Any], Sequence[Path | str], tuple[Callable | None, list[int]]], eval_fn: Callable) -> tuple[bool, dict[str, int]]:
	grant = spec.get('policy_grant')
	has_proj = isinstance(grant, Mapping) and (sdir / 'Df/Harness/Policy/ActivePolicyProjection.py').is_file() and (sdir / 'Df/Harness/Gate/ActiveTurnPointer.py').is_file()
	if not has_proj:
		r = (False, {'compactor_rescans': 0, 'index_bytes_written': 0, 'subprocesses': 0, 'tx_opens': 0})
	else:
		_apply_table_policy(grant, grant['empty_policy'])
		m_d, dec_d = measure_step(ctx[0], ctx[1], lambda: eval_fn(spec['table_payload']), ctx[2])
		if not isinstance(dec_d, Mapping) or 'deny' != dec_d.get('decision'):
			raise RuntimeError(f'PreToolUse canary table_pay deny branch returned {dec_d!r}')
		_apply_table_policy(grant, grant['allow_policy'])
		r = (True, m_d)
	return r
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_large_spec()`
# @used-by :func:`run_small_spec()`
# @used-by tests/61–80/72.py::T72::t4
def install_canary_audit(tx_path: Path | str, *, add_audit_hook: Callable=sys.addaudithook) -> dict[str, Any]:
	tx_norm = _norm_audit_path(tx_path)
	st: dict[str, Any] = {'active': False, 'appended': set(), 'overwritten': set(), 'replace_bytes': 0, 'replaced': set(), 'subprocesses': 0, 'tx_opens': 0}
	# @used-by :func:`install_canary_audit()`
	def _hook(event: str, args: tuple) -> None:
		if not st['active']:
			return
		if 'subprocess.Popen' == event:
			st['subprocesses'] += 1
		elif 'open' == event and 3 <= len(args):
			_record_open_event(st, tx_norm, args)
		elif event in ('os.replace', 'os.rename') and 2 <= len(args):
			_record_replace_event(st, args)
	add_audit_hook(_hook)
	return st
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :mod:`Df.Harness.lib.canary_audit_runner`
# @used-by tests/61–80/72.py::T72::t10
def main(argv: Sequence[str] | None=None) -> int:
	args = list(sys.argv[1:] if None is argv else argv)
	if not args:
		raise SystemExit('canary_audit_runner requires <spec_json> path')
	spec = json.loads(Path(args[0]).read_text(encoding='utf-8'))
	res = run_spec(spec)
	if None is not res:
		print(json.dumps(res, sort_keys=True))
	return 0
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_execute_small_body()`
# @used-by :func:`_run_large_iteration()`
# @used-by :func:`_verify_table_policy_branches()`
# @used-by tests/61–80/72.py::T72::t4
def measure_step(st: dict[str, Any], idx_dirs: Sequence[Path | str], fn: Callable, trace_hooks: tuple[Callable | None, list[int]] | None=None) -> tuple[dict[str, int], Any]:
	clear_fn, comp_ctr = trace_hooks if None is not trace_hooks else (None, [0])
	if callable(clear_fn):
		clear_fn()
	pre = _snap_idx_sizes(idx_dirs)
	st.update({'appended': set(), 'overwritten': set(), 'replace_bytes': 0, 'replaced': set(), 'subprocesses': 0, 'tx_opens': 0})
	comp_ctr[0] = 0
	st['active'] = True
	try:
		out = fn()
	finally:
		st['active'] = False
	return ({'compactor_rescans': comp_ctr[0], 'index_bytes_written': _step_written_bytes(st, pre), 'subprocesses': st['subprocesses'], 'tx_opens': st['tx_opens']}, out)
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_spec()`
# @used-by tests/61–80/72.py::T72::t5
# @used-by tests/61–80/72.py::T72::t8
def run_large_spec(spec: Mapping[str, Any], *, eval_fn: Callable | None=None, add_audit_hook: Callable=sys.addaudithook) -> dict[str, Any] | None:
	sdir, tx = (Path(spec['staging']).resolve() / 'scripts', Path(spec['transcript']))
	fn = eval_fn if None is not eval_fn else _load_eval_fn(sdir, '_large_canary_rg')
	if None is fn:
		r: dict[str, Any] | None = None
	else:
		ctx = (install_canary_audit(tx, add_audit_hook=add_audit_hook), tuple(spec['idx_dirs']), wire_trace_hooks(sdir))
		r = _execute_large_body(sdir, spec, ctx, fn)
	return r
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_spec()`
def run_small_spec(spec: Mapping[str, Any], *, eval_fn: Callable | None=None, add_audit_hook: Callable=sys.addaudithook) -> dict[str, Any] | None:
	sdir, tx = (Path(spec['staging']).resolve() / 'scripts', Path(spec['transcript']))
	fn = eval_fn if None is not eval_fn else _load_eval_fn(sdir, '_canary_rg')
	if None is fn:
		r: dict[str, Any] | None = None
	else:
		ctx = (install_canary_audit(tx, add_audit_hook=add_audit_hook), tuple(spec['idx_dirs']), wire_trace_hooks(sdir))
		r = _execute_small_body(spec, tx, ctx, fn)
	return r
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`main()`
def run_spec(spec: Mapping[str, Any], *, eval_fn: Callable | None=None, add_audit_hook: Callable=sys.addaudithook) -> dict[str, Any] | None:
	mode = str(spec.get('mode') or '').strip()
	if 'small' == mode:
		r = run_small_spec(spec, eval_fn=eval_fn, add_audit_hook=add_audit_hook)
	elif 'large' == mode:
		r = run_large_spec(spec, eval_fn=eval_fn, add_audit_hook=add_audit_hook)
	else:
		raise ValueError(f'Unknown canary_audit_runner mode: {mode!r}')
	return r
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_large_spec()`
# @used-by :func:`run_small_spec()`
# @used-by tests/61–80/72.py::T72::t3
def wire_trace_hooks(sdir: Path, *, import_fn: Callable=importlib.import_module) -> tuple[Callable | None, list[int]]:
	clear_fn, comp_ctr = (None, [0])
	if (sdir / 'Df/Harness/lib/hook_trace_cache.py').is_file():
		clear_fn = getattr(import_fn('Df.Harness.lib.hook_trace_cache'), 'dfh_clear_in_process_trace_cache')
	if (sdir / 'Df/Harness/Hook/TracePayloadCompactor.py').is_file():
		comp_cls = getattr(import_fn('Df.Harness.Hook.TracePayloadCompactor'), 'TracePayloadCompactor')
		orig_compact = comp_cls.compact_tool_calls.__func__
		# @used-by :func:`wire_trace_hooks()`
		@classmethod
		def _spy_compact(cls, *a, **kw):
			comp_ctr[0] += 1
			return orig_compact(cls, *a, **kw)
		comp_cls.compact_tool_calls = _spy_compact
	return (clear_fn, comp_ctr)
if '__main__' == __name__:
	raise SystemExit(main())
