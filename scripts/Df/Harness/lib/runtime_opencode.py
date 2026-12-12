# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.path_discovery import dfh_default_platform_paths
from Df.Harness.lib.runtime_context import CONTEXT_INSTANCE
from Df.Harness.lib.runtime_conversations import dfh_find_conversation_instance, dfh_safe_load_cfg
from Df.Harness.lib.runtime_instances import dfh_extract_platform_instances, dfh_instance_entry, dfh_platform_key_for_adapter
import os
# 2026-12-12 "Register OpenCode platform layout and A0.O/A6.O profile resolution in runtime and paths": https://github.com/dmitry-ai/harness/issues/687
# @used-by :func:`dfh_resolve_opencode_paths()`
def _build_oc_paths_dict(matched: dict | None, data_dir: Path, db_path: Path) -> dict[str, Any]:
	sp = dict((matched or {}).get('system_paths') or {})
	sp_p = lambda key, default: Path(sp[key]) if sp.get(key) else default
	home_p = sp_p('home', data_dir.parent.parent.parent if '.local' == data_dir.parent.parent.name else (data_dir.parent.parent / 'home' if 'data' == data_dir.parent.name else data_dir))
	cfg_p = sp_p('config_dir', data_dir.parent.parent / 'config/opencode' if 'data' == data_dir.parent.name else home_p / '.config/opencode')
	state_p = sp_p('state_dir', home_p / '.local/state/opencode')
	return {'agents_dir': sp_p('agents_dir', cfg_p / 'agents'), 'backend_dir': data_dir, 'config_dir': cfg_p, 'config_jsonc': sp_p('config_jsonc', cfg_p / 'opencode.jsonc'), 'data_dir': data_dir, 'db_path': db_path, 'home': home_p, 'instance': matched.get('id') if matched else None, 'plugins_dir': sp_p('plugins_dir', cfg_p / 'plugins'), 'service_config_json': sp_p('service_config_json', cfg_p / 'service.json'), 'service_json': sp_p('service_json', state_p / 'service.json'), 'skills_dir': sp_p('skills_dir', cfg_p / 'skills'), 'state_dir': state_p, 'system_paths': sp}
# @used-by :func:`_resolve_oc_explicit_backend()`
def _match_oc_by_backend(db_res: Path, data_res: Path, oc_insts: dict, explicit_id: str | None) -> dict | None:
	exp_cand = _match_oc_instance_key(oc_insts, explicit_id) if explicit_id else None
	if None is not exp_cand and _oc_entry_owns_backend(exp_cand, db_res, data_res):
		r: dict | None = exp_cand
	else:
		r = next((cand for cand in oc_insts.values() if _oc_entry_owns_backend(cand, db_res, data_res)), None)
	return r
# @used-by :func:`_match_oc_by_backend()`
# @used-by :func:`_oc_env_match()`
# @used-by :func:`_resolve_oc_auto()`
def _match_oc_instance_key(oc_insts: dict, raw_id: str | None) -> dict | None:
	tok = str(raw_id or '').strip()
	r: dict | None = None
	if tok:
		low = tok.lower()
		r = oc_insts.get(tok) or next((item for item in oc_insts.values() if low in (str(item.get('profile_id') or '').lower(), str(item.get('id') or '').lower())), None)
	return r
# @used-by :func:`_match_oc_by_backend()`
def _oc_entry_owns_backend(cand: dict, db_res: Path, data_res: Path) -> bool:
	sp = cand.get('system_paths') or {}
	c_db = Path(sp['db_path']).resolve() if sp.get('db_path') else None
	c_dd = Path(sp['data_dir']).resolve() if sp.get('data_dir') else None
	return c_db == db_res or c_dd == data_res
# @used-by :func:`_oc_env_match()`
def _oc_entry_profile_root(cand: dict) -> Path | None:
	sp = cand.get('system_paths') or {}
	raw_dd = sp.get('data_dir')
	r: Path | None = None
	if raw_dd:
		dd = Path(raw_dd).resolve()
		r = dd.parent.parent if 'data' == dd.parent.name else dd
	return r
# @used-by :func:`_resolve_oc_auto()`
# @used-by :func:`_resolve_oc_by_conversation()`
def _oc_env_match(oc_insts: dict) -> dict | None:
	r = _match_oc_instance_key(oc_insts, os.environ.get('OPENCODE_INSTANCE'))
	if None is r:
		test_root = str(os.environ.get('OPENCODE_DESKTOP_TEST_ROOT') or '').strip()
		if test_root:
			tr_res = Path(test_root).resolve()
			matches = [cand for cand in oc_insts.values() if _oc_entry_profile_root(cand) == tr_res]
			if 1 == len(matches):
				r = matches[0]
		else:
			r = _match_oc_instance_key(oc_insts, os.environ.get('OPENCODE_ACCOUNT'))
	return r
# @used-by :func:`dfh_resolve_opencode_paths()`
def _resolve_oc_auto(oc_insts: dict, oc_plat: str | None, cfg_all: dict | None, explicit_inst: str | None, conversation_id: str | None, settings_fn: Any, find_conv_fn: Any, instances_fn: Any) -> tuple[dict | None, Path, Path]:
	matched = _match_oc_instance_key(oc_insts, explicit_inst)
	if None is matched and explicit_inst:
		matched = dfh_instance_entry(explicit_inst, platform=oc_plat or 'opencode', config=cfg_all, include_disabled=True, settings_fn=settings_fn, instances_fn=instances_fn)
	if None is matched and conversation_id and cfg_all and oc_plat and oc_plat in cfg_all.get('platforms', {}):
		matched = _resolve_oc_by_conversation(oc_insts, oc_plat, cfg_all, conversation_id, find_conv_fn)
	if None is matched:
		matched = _oc_env_match(oc_insts) or next((c for c in oc_insts.values() if c.get('primary')), next(iter(oc_insts.values()), None))
	sp = (matched or {}).get('system_paths') or {}
	raw_dd = sp.get('data_dir') or (str(Path(sp['db_path']).parent) if sp.get('db_path') else None)
	if not raw_dd:
		defaults = dfh_default_platform_paths('opencode')
		raw_dd = defaults.get('data_dir') or str(Path.home() / '.local/share/opencode')
	data_dir = Path(raw_dd).resolve()
	db_path = Path(sp['db_path'] if sp.get('db_path') else (data_dir / 'opencode.db')).resolve()
	return (matched, data_dir, db_path)
# @used-by :func:`_resolve_oc_auto()`
def _resolve_oc_by_conversation(oc_insts: dict, oc_plat: str, cfg_all: dict, conversation_id: str, find_conv_fn: Any) -> dict | None:
	finder = find_conv_fn or dfh_find_conversation_instance
	matches = finder(conversation_id, platform=oc_plat, config=cfg_all, include_disabled=True)
	r: dict | None = None
	if 1 == len(matches):
		r = oc_insts.get(matches[0]['id']) or {'id': matches[0]['id'], 'system_paths': matches[0]['system_paths']}
	elif 1 < len(matches):
		env_hit = _oc_env_match(oc_insts)
		if None is not env_hit and env_hit['id'] in {m['id'] for m in matches}:
			r = env_hit
		else:
			ids = ', '.join((m['id'] for m in matches))
			raise ValueError(f'Session ID {conversation_id} exists in multiple OpenCode instances ({ids}); pass --instance')
	return r
# @used-by :func:`dfh_resolve_opencode_paths()`
def _resolve_oc_explicit_backend(backend: Any, oc_insts: dict, explicit_inst: str | None) -> tuple[dict | None, Path, Path]:
	cand = Path(backend).resolve()
	if cand.is_file() or 'opencode.db' == cand.name.lower() or cand.suffix.lower() in ('.db', '.sqlite', '.sqlite3'):
		data_dir, db_path = (cand.parent, cand)
	elif (cand / 'opencode.db').is_file() or ('opencode' == cand.name.lower() and cand.parent.name.lower() in ('data', 'share')):
		data_dir, db_path = (cand, cand / 'opencode.db')
	elif (cand / 'data/opencode/opencode.db').is_file() or (cand / 'data/opencode').is_dir():
		data_dir = (cand / 'data/opencode').resolve()
		db_path = data_dir / 'opencode.db'
	elif 'home' == cand.name.lower() and ((cand.parent / 'data/opencode/opencode.db').is_file() or (cand.parent / 'data/opencode').is_dir()):
		data_dir = (cand.parent / 'data/opencode').resolve()
		db_path = data_dir / 'opencode.db'
	elif (cand / '.local/share/opencode/opencode.db').is_file() or (cand / '.local/share/opencode').is_dir():
		data_dir = (cand / '.local/share/opencode').resolve()
		db_path = data_dir / 'opencode.db'
	else:
		data_dir, db_path = (cand, cand / 'opencode.db')
	return (_match_oc_by_backend(db_path, data_dir, oc_insts, explicit_inst), data_dir, db_path)
# @used-by :func:`Df.Harness.lib.hook_opencode_ops.dfh_resolve_opencode_hook_db()`
# @used-by :func:`Df.Harness.lib.oc_db.dfh_oc_paths()`
# @used-by :func:`agent_tools.runtime.resolve_opencode_paths()`
# @used-by :meth:`Df.Harness.Journal.OpenCodeLiveness.OpenCodeLiveness.resolve_db()`
def dfh_resolve_opencode_paths(backend: Any=None, *, instance: str | None=None, conversation_id: str | None=None, config: dict | None=None, settings_fn: Any=None, find_conv_fn: Any=None, instances_fn: Any=None) -> dict[str, Any]:
	cfg_all = dfh_safe_load_cfg(config, settings_fn, reraise=None is backend)
	oc_plat = dfh_platform_key_for_adapter('opencode', cfg_all, settings_fn=settings_fn) if cfg_all else 'opencode'
	oc_cfg = ((cfg_all or {}).get('platforms') or {}).get(oc_plat) if oc_plat else None
	oc_insts = dfh_extract_platform_instances(oc_cfg, platform=oc_plat, include_disabled=True) if isinstance(oc_cfg, dict) else {}
	explicit_inst = instance or CONTEXT_INSTANCE.get() or os.environ.get('UPWORK_INSTANCE')
	if None is not backend:
		matched, data_dir, db_path = _resolve_oc_explicit_backend(backend, oc_insts, explicit_inst)
	else:
		matched, data_dir, db_path = _resolve_oc_auto(oc_insts, oc_plat, cfg_all, explicit_inst, conversation_id, settings_fn, find_conv_fn, instances_fn)
	return _build_oc_paths_dict(matched, data_dir, db_path)
