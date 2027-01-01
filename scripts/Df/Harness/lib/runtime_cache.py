# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from Df.Harness.Runtime.AddonsProfileAdapter import AddonsProfileAdapter
from Df.Harness.lib.path_resolve import dfh_load_registry
import os
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-11-28 "Implement AddonsProfileAdapter with stat-keyed runtime cache invalidation": https://github.com/dmitry-ai/harness/issues/465
_DERIVED_CACHE: dict[tuple, Any] = {}
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
_MISSING = object()
_SCAN_MEMO: ContextVar[dict[Any, Any] | None] = ContextVar('dfh_runtime_scan_memo', default=None)
_SETTINGS_CACHE: dict[tuple, tuple[dict, tuple[tuple[Path, tuple | None], ...]]] = {}
_SKIP_SHELL_VIOLATIONS: ContextVar[bool] = ContextVar('harness_skip_shell_violations', default=False)
# @used-by :func:`_compute_browser_perimeter()`
def _collect_one_session(sess: dict, ports: set[int], profile_dirs: set[str], active_port_files: set[str]) -> None:
	for ep_key in ('endpoint', 'fallback_endpoint'):
		ep_val = sess.get(ep_key)
		if isinstance(ep_val, str) and ep_val.strip():
			parsed = urlsplit(ep_val.strip())
			if parsed.port:
				ports.add(int(parsed.port))
	dap = sess.get('devtools_active_port')
	if isinstance(dap, str) and dap.strip():
		active_port_files.add(dap.strip().replace('\\', '/').rstrip('/').casefold())
	prof = sess.get('profile')
	prof_path = prof.get('path') if isinstance(prof, dict) else None
	if isinstance(prof_path, str) and prof_path.strip():
		profile_dirs.add(prof_path.strip().replace('\\', '/').rstrip('/').casefold())
# @used-by :func:`_resolve_addon_roots()`
# @used-by :func:`dfh_cached_addon_roots()`
def _compute_addon_roots(cfg_all: dict, expand_fn) -> tuple[Path, ...]:
	roots: list[Path] = []
	for plat_cfg in ((cfg_all or {}).get('platforms') or {}).values():
		if isinstance(plat_cfg, dict):
			_extract_platform_addon_roots(plat_cfg, expand_fn, roots)
	return tuple(dict.fromkeys(roots))
# @used-by :func:`_resolve_browser_perimeter()`
# @used-by :func:`dfh_cached_browser_perimeter()`
def _compute_browser_perimeter(cfg: dict) -> dict:
	ports: set[int] = set()
	profile_dirs: set[str] = set()
	active_port_files: set[str] = set()
	for plat_cfg in ((cfg or {}).get('platforms') or {}).values():
		browser = plat_cfg.get('browser') if isinstance(plat_cfg, dict) else None
		p = browser.get('cdp_port') if isinstance(browser, dict) else None
		if isinstance(p, int) and 0 < p < 65536:
			ports.add(p)
	sessions = ((cfg or {}).get('text') or {}).get('browser', {}).get('sessions')
	if isinstance(sessions, dict):
		for sess in sessions.values():
			if isinstance(sess, dict):
				_collect_one_session(sess, ports, profile_dirs, active_port_files)
	return {'active_port_files': sorted(active_port_files), 'ports': sorted(ports), 'profile_dirs': sorted(profile_dirs)}
# @used-by :func:`dfh_load_cached_settings()`
def _copy_json(value: Any) -> Any:
	if isinstance(value, dict):
		r: Any = {k: _copy_json(v) for k, v in value.items()}
	elif isinstance(value, list):
		r = [_copy_json(v) for v in value]
	else:
		r = value
	return r
# @used-by :func:`dfh_load_cached_settings_readonly()`
def _env_digest() -> tuple[tuple[str, str], ...]:
	return tuple(sorted(os.environ.items()))
# @used-by :func:`_compute_addon_roots()`
def _extract_platform_addon_roots(plat_cfg: dict, expand_fn, roots: list[Path]) -> None:
	addons_cfg = plat_cfg.get('addons')
	code_dir = addons_cfg.get('code_dir') if isinstance(addons_cfg, dict) else None
	if isinstance(code_dir, str) and code_dir.strip():
		roots.append(Path(expand_fn(code_dir)).resolve())
	ui_manage = plat_cfg.get('ui_manage')
	if isinstance(ui_manage, str) and ui_manage.strip():
		for anc in Path(expand_fn(ui_manage)).resolve().parents:
			if 'code' == anc.name.lower() and (anc.parent / '_').is_dir():
				roots.append(anc)
				break
# @used-by :func:`_load_uncached_settings()`
# @used-by :func:`dfh_load_cached_settings_readonly()`
# @used-by tests/181–200/198.py::T198::t6
def _file_stat_key(path: Path | None) -> tuple | None:
	r = None
	if None is not path:
		try:
			st = os.stat(path)
			r = (os.path.normcase(os.path.abspath(path)), st.st_mtime_ns, st.st_size)
		except OSError:
			r = None
	return r
# 2026-12-31
# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
# https://github.com/dmitry-ai/harness/issues/1446
# @used-by :func:`dfh_load_cached_settings_readonly()`
def _has_corrupt_config(runtime_file: Path) -> bool:
	from Df.Harness.Config.LkgConfigHealer import LkgConfigHealer
	return LkgConfigHealer.has_corrupt_bytes(runtime_file) or LkgConfigHealer.has_corrupt_bytes(runtime_file.parent / 'paths.json')
# @used-by :func:`_safe_default_readonly()`
def _load_default_readonly(runtime_mod) -> tuple[tuple | None, dict]:
	if runtime_mod.settings is not runtime_mod._UNPATCHED_SETTINGS:
		r = (None, runtime_mod.settings())
	else:
		rt_file = runtime_mod.default_runtime_file(runtime_mod.PRIMARY, runtime_mod._CODE_ANCHOR, runtime_mod.DEFAULT_REGISTRY_FILE)
		r = dfh_load_cached_settings_readonly(rt_file, runtime_mod._validate_runtime)
	return r
# 2026-11-28 "Implement AddonsProfileAdapter with stat-keyed runtime cache invalidation": https://github.com/dmitry-ai/harness/issues/465
# @used-by :func:`dfh_load_cached_settings_readonly()`
def _load_uncached_settings(runtime_file: Path, validate_fn) -> tuple[dict, tuple[tuple[Path, tuple | None], ...]]:
	# 2026-12-31
	# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
	# https://github.com/dmitry-ai/harness/issues/1446
	from Df.Harness.Config.LkgConfigHealer import LkgConfigHealer
	raw, healed = LkgConfigHealer.load_json_with_heal(runtime_file)
	if healed:
		dfh_clear_runtime_cache()
	reg_rel = raw.get('paths_registry') if isinstance(raw, dict) else None
	has_custom = isinstance(reg_rel, str) and bool(reg_rel.strip())
	reg_cand = runtime_file.parent / reg_rel if has_custom else runtime_file.parent / 'paths.json'
	reg = dfh_load_registry(reg_cand if reg_cand.is_file() else None, primary=runtime_file.parent if (runtime_file.parent / 'rules').is_dir() else None)
	extra_paths: list[Path] = [reg_cand] if has_custom else []
	extra_paths.extend(AddonsProfileAdapter(reg).apply(raw))
	value = reg.expand_data(raw)
	validate_fn(value)
	return (value, tuple(((p, _file_stat_key(p)) for p in dict.fromkeys(extra_paths))))
# @used-by :func:`_resolve_addon_roots()`
# @used-by :func:`_resolve_browser_perimeter()`
def _put_derived(dkey: tuple, value: Any) -> Any:
	if 64 < len(_DERIVED_CACHE):
		_DERIVED_CACHE.clear()
	_DERIVED_CACHE[dkey] = value
	return value
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
# @used-by :func:`dfh_cached_addon_roots()`
def _resolve_addon_roots(runtime_mod, expand_fn) -> list[Path]:
	entry_key, cfg = _safe_default_readonly(runtime_mod)
	if None is entry_key or None is getattr(expand_fn, '__hash__', None):
		r = list(_compute_addon_roots(cfg, expand_fn))
	else:
		dkey = ('addon_roots', entry_key, expand_fn)
		cached = _DERIVED_CACHE.get(dkey)
		if None is cached:
			cached = _put_derived(dkey, _compute_addon_roots(cfg, expand_fn))
		r = list(cached)
	return r
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
# @used-by :func:`dfh_cached_browser_perimeter()`
def _resolve_browser_perimeter(runtime_mod) -> dict:
	entry_key, cfg = _safe_default_readonly(runtime_mod)
	if None is entry_key:
		r = _compute_browser_perimeter(cfg)
	else:
		dkey = ('browser_perimeter', entry_key)
		cached = _DERIVED_CACHE.get(dkey)
		if None is cached:
			cached = _put_derived(dkey, _compute_browser_perimeter(cfg))
		r = {'active_port_files': list(cached['active_port_files']), 'ports': list(cached['ports']), 'profile_dirs': list(cached['profile_dirs'])}
	return r
# @used-by :func:`_resolve_addon_roots()`
# @used-by :func:`_resolve_browser_perimeter()`
def _safe_default_readonly(runtime_mod) -> tuple[tuple | None, dict]:
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	memo = _scan_memo_active(runtime_mod)
	hit, cached = _scan_memo_get(memo, 'default_readonly', (runtime_mod,))
	if hit:
		r = cached
	else:
		try:
			r = _load_default_readonly(runtime_mod)
		except Exception:
			r = (None, {})
		_scan_memo_put(memo, 'default_readonly', (runtime_mod,), r)
	return r
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
# @used-by :func:`_safe_default_readonly()`
# @used-by :func:`dfh_cached_addon_roots()`
# @used-by :func:`dfh_cached_browser_perimeter()`
def _scan_memo_active(runtime_mod) -> dict[Any, Any] | None:
	memo = _SCAN_MEMO.get()
	unpatched = getattr(runtime_mod, '_UNPATCHED_SETTINGS', _MISSING)
	return memo if None is not memo and _MISSING is not unpatched and getattr(runtime_mod, 'settings', _MISSING) is unpatched else None
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
# @used-by :func:`_safe_default_readonly()`
# @used-by :func:`dfh_cached_addon_roots()`
# @used-by :func:`dfh_cached_browser_perimeter()`
def _scan_memo_get(memo: dict[Any, Any] | None, tag: str, objs: tuple[Any, ...]) -> tuple[bool, Any]:
	entry = memo.get((tag, *(id(o) for o in objs))) if None is not memo else None
	ok = None is not entry and len(entry[0]) == len(objs) and all((a is b for a, b in zip(entry[0], objs)))
	return (True, entry[1]) if ok else (False, None)
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
# @used-by :func:`_safe_default_readonly()`
# @used-by :func:`dfh_cached_addon_roots()`
# @used-by :func:`dfh_cached_browser_perimeter()`
def _scan_memo_put(memo: dict[Any, Any] | None, tag: str, objs: tuple[Any, ...], value: Any) -> None:
	if None is not memo:
		memo[(tag, *(id(o) for o in objs))] = (objs, value)
# @used-by :func:`Df.Harness.lib.hook_addon_ops.dfh_touches_antigravity_addons()`
# @used-by :func:`agent_tools.runtime.sanctioned_addon_code_roots()`
# @used-by :meth:`Df.Harness.Git.CdpBypassAudit.CdpBypassAudit.__is_sanctioned_addon()`
# @used-by :mod:`agent_tools.runtime_cache`
# @used-by tests/241–260/247.py::T247::t1
# @used-by tests/241–260/247.py::T247::t5
def dfh_cached_addon_roots(config, runtime_mod, expand_fn) -> list[Path]:
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	if None is not config:
		r = list(_compute_addon_roots(config, expand_fn))
	else:
		memo = _scan_memo_active(runtime_mod)
		hit, cached = _scan_memo_get(memo, 'addon_roots', (runtime_mod, expand_fn))
		if hit:
			r = list(cached)
		else:
			r = _resolve_addon_roots(runtime_mod, expand_fn)
			_scan_memo_put(memo, 'addon_roots', (runtime_mod, expand_fn), tuple(r))
	return r
# @used-by :func:`Df.Harness.lib.shell.dfh_protected_browser_perimeter()`
# @used-by :mod:`agent_tools.runtime_cache`
# @used-by tests/241–260/247.py::T247::t1
# @used-by tests/241–260/247.py::T247::t5
def dfh_cached_browser_perimeter(config, runtime_mod) -> dict:
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	if None is not config:
		r = _compute_browser_perimeter(config)
	else:
		memo = _scan_memo_active(runtime_mod)
		hit, cached = _scan_memo_get(memo, 'browser_perimeter', (runtime_mod,))
		if hit:
			r = {'active_port_files': list(cached['active_port_files']), 'ports': list(cached['ports']), 'profile_dirs': list(cached['profile_dirs'])}
		else:
			r = _resolve_browser_perimeter(runtime_mod)
			_scan_memo_put(memo, 'browser_perimeter', (runtime_mod,), {'active_port_files': list(r['active_port_files']), 'ports': list(r['ports']), 'profile_dirs': list(r['profile_dirs'])})
	return r
# @used-by :func:`Df.Harness.lib.path_state.dfh_clear_path_cache()`
# @used-by :func:`_load_uncached_settings()`
# @used-by :mod:`agent_tools.runtime_cache`
# @used-by tests/181–200/198.py::T198::t4
# @used-by tests/241–260/247.py::T247::t1
def dfh_clear_runtime_cache() -> None:
	_SETTINGS_CACHE.clear()
	_DERIVED_CACHE.clear()
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	if None is not (memo := _SCAN_MEMO.get()):
		memo.clear()
	try:
		from agent_tools.evidence_loader import clear_observation_cache
		clear_observation_cache()
	except Exception:
		pass
# @used-by :meth:`Df.Harness.Runtime.SettingsLoader.SettingsLoader.run()`
# @used-by :mod:`agent_tools.runtime_cache`
# @used-by tests/181–200/198.py::T198::t4
# @used-by tests/181–200/198.py::T198::t6
def dfh_load_cached_settings(runtime_file: Path, validate_fn) -> dict:
	_, value = dfh_load_cached_settings_readonly(runtime_file, validate_fn)
	return _copy_json(value)
# 2026-11-28 "Implement AddonsProfileAdapter with stat-keyed runtime cache invalidation": https://github.com/dmitry-ai/harness/issues/465
# @used-by :func:`_load_default_readonly()`
# @used-by :func:`dfh_load_cached_settings()`
# @used-by :mod:`agent_tools.runtime_cache`
def dfh_load_cached_settings_readonly(runtime_file: Path, validate_fn) -> tuple[tuple | None, dict]:
	rt_stat = _file_stat_key(runtime_file)
	if None is rt_stat:
		value, _ = _load_uncached_settings(runtime_file, validate_fn)
		r = (None, value)
	else:
		# 2026-12-31
		# "Auto-heal NUL-corrupted boot configs via LkgConfigHealer":
		# https://github.com/dmitry-ai/harness/issues/1446
		corrupt = _has_corrupt_config(runtime_file)
		key = (rt_stat, _file_stat_key(runtime_file.parent / 'paths.json'), _env_digest())
		hit = None if corrupt else _SETTINGS_CACHE.get(key)
		if None is not hit and all((_file_stat_key(p) == st for p, st in hit[1])):
			r = ((*key, hit[1]), hit[0])
		else:
			value, extra_stats = _load_uncached_settings(runtime_file, validate_fn)
			key = (_file_stat_key(runtime_file), _file_stat_key(runtime_file.parent / 'paths.json'), _env_digest())
			if 32 < len(_SETTINGS_CACHE):
				_SETTINGS_CACHE.clear()
			_SETTINGS_CACHE[key] = (value, extra_stats)
			r = ((*key, extra_stats), value)
	return r
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.scan()`
# @used-by tests/241–260/247.py::T247::t1
# @used-by tests/241–260/247.py::T247::t5
@contextmanager
def dfh_runtime_scan_memo():
	prev = _SCAN_MEMO.get()
	tok = _SCAN_MEMO.set({} if None is prev else prev)
	try:
		yield
	finally:
		_SCAN_MEMO.reset(tok)
# @used-by :func:`Df.Harness.lib.trace_effects._record_shell_effects()`
# @used-by :mod:`agent_tools.runtime_cache`
def dfh_run_shell_violation_scan(fn, *args, **kwargs) -> None:
	if not _SKIP_SHELL_VIOLATIONS.get():
		fn(*args, **kwargs)
# @used-by :func:`Df.Harness.lib.completion_recovery._scan_readonly_turn()`
# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.resolve_active_turn_consent()`
# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__resolve_active_context()`
# @used-by :mod:`agent_tools.runtime_cache`
@contextmanager
def dfh_skip_shell_violations():
	token = _SKIP_SHELL_VIOLATIONS.set(True)
	try:
		yield
	finally:
		_SKIP_SHELL_VIOLATIONS.reset(token)
