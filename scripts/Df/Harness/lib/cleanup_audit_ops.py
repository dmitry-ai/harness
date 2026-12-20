# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo
from Df.Core.lib.array.first import df_first
from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
from Df.Core.lib.text.n.normalize import df_normalize
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.path_resolve import dfh_store_path, dfh_store_value, dfh_var_value, dfh_workspace_override
from Df.Harness.lib.path_template import dfh_path_key
from Df.Harness.lib.storage import dfh_create_bytes
from agent_tools.meta.formatting import posix_path
from agent_tools.meta.headers import render_metadata_header, strip_leading_metadata_header
import hashlib
import json
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
ORDERED_META_KEYS = ('Time', 'Project', 'Journal', 'Agent', 'Trace')
# @used-by :func:`_extract_removed_record()`
def _collect_instance_rollbacks(ag_val: dict) -> tuple[dict[str, dict], dict[str, dict]]:
	instances: dict[str, dict] = {}
	folder_snaps: dict[str, dict] = {}
	inst_map = ag_val.get('instances') if isinstance(ag_val.get('instances'), dict) else {'default': ag_val}
	for iid, rec in inst_map.items():
		if not isinstance(rec, dict):
			continue
		rb = rec.pop('rollback', None)
		rb_dict = rb if isinstance(rb, dict) else {}
		snaps = [{'id': p['id'], 'payload_base64': p['payload']} for p in rb_dict.get('projects') or () if isinstance(p, dict) and p.get('id') and p.get('payload')]
		instances[str(iid)] = {'project_ids': list(rec.get('removed_projects') or ()), 'snapshots': snaps}
		if rb_dict.get('folders') or rb_dict.get('assignments'):
			folder_snaps[str(iid)] = {'folders': list(rb_dict.get('folders') or ()), 'assignments': dict(rb_dict.get('assignments') or {})}
	return (instances, folder_snaps)
# @used-by :func:`dfh_build_manifest_payload()`
def _extract_removed_record(entry: dict) -> dict[str, Any]:
	ag_val = entry.get('antigravity') if isinstance(entry.get('antigravity'), dict) else {}
	instances, folder_snaps = _collect_instance_rollbacks(ag_val) if ag_val else ({}, {})
	raw_ids = ag_val.get('removed_projects') or (entry.get('native_projects') or {}).get('antigravity') or ()
	project_ids = dfa_unique_fast([str(pid) for pid in raw_ids if pid])
	removed_folders = dfa_unique_fast([str(fid) for fid in (ag_val.get('removed_folders') or ()) if fid])
	return {
		'root': entry.get('root'),
		'job_id': entry.get('job_id'),
		'project_id': df_first(project_ids),
		'project_ids': project_ids,
		'instances': instances,
		'removed_folders': removed_folders,
		'folder_snapshots': folder_snaps,
		'created_at': entry.get('created_at'),
		'effective_activity_at': entry.get('effective_activity_at'),
		'age_basis': entry.get('age_basis'),
		'conversations': entry.get('conversations') or {},
	}
# @used-by :func:`dfh_build_manifest_payload()`
def _project_summary_entry(entry: dict) -> dict[str, Any]:
	r = {'root': entry.get('root'), 'job_id': entry.get('job_id'), 'status': entry.get('status'), 'created_at': entry.get('created_at'), 'effective_activity_at': entry.get('effective_activity_at'), 'age_basis': entry.get('age_basis'), 'conversations': entry.get('conversations') or {}}
	if entry.get('error'):
		r['error'] = entry['error']
	return r
# @used-by :func:`dfh_write_cleanup_manifest()`
def dfh_build_manifest_payload(result: dict, now: datetime, timestamp: str, meta: dict[str, Any]) -> dict[str, Any]:
	projects = [e for e in result.get('projects') or () if isinstance(e, dict)]
	removed = [_extract_removed_record(e) for e in projects if 'removed' == e.get('status')]
	summary = [_project_summary_entry(e) for e in projects]
	base = {k: result.get(k) for k in ('mode', 'platform', 'cutoff', 'complete', 'active_instances', 'history_instances', 'skipped_disabled_instances', 'counts', 'discovery')}
	return {'schema_version': 1, 'timestamp': timestamp, 'recorded_at': now.isoformat(), **base, 'metadata': meta, 'removed_projects': removed, 'projects': summary, 'issues': result.get('issues') or []}
# @used-by :func:`dfh_record_cleanup_answer_log()`
# @used-by :func:`dfh_write_cleanup_manifest()`
def dfh_create_unique_log_file(directory: Path, local: datetime, ext: str, payload: bytes, linked_fn) -> Path:
	if linked_fn(directory):
		raise ValueError('Cleanup log directory must not be linked')
	directory.mkdir(parents=True, exist_ok=True)
	number = 1
	while True:
		suffix = '' if 1 == number else f'--{number}'
		target = directory / f'{local:%d--%H-%M}{suffix}.{ext}'
		try:
			dfh_create_bytes(target, payload)
			break
		except FileExistsError:
			number += 1
	if target.read_bytes() != payload:
		raise OSError('Cleanup audit log read-back mismatch')
	return target
# @used-by :func:`dfh_record_cleanup_answer_log()`
def dfh_find_recent_manifest(directory: Path, moment: datetime) -> Path | None:
	r: Path | None = None
	if directory.is_dir():
		cutoff = (moment - timedelta(minutes=15)).timestamp()
		cands = [p for p in directory.glob('*.json') if p.is_file() and p.stat().st_mtime >= cutoff]
		if cands:
			r = max(cands, key=lambda p: (p.stat().st_mtime_ns, p.name))
	return r
# @used-by :func:`dfh_record_cleanup_answer_log()`
# @used-by :func:`dfh_write_cleanup_manifest()`
def dfh_istanbul_stamp(now: datetime | None) -> tuple[datetime, str]:
	moment = now or datetime.now(timezone.utc)
	if None is moment.tzinfo or None is moment.utcoffset():
		raise ValueError('Cleanup report time must include a timezone')
	local = moment.astimezone(ZoneInfo('Europe/Istanbul'))
	offset = int(local.utcoffset().total_seconds() / 60)
	hours, minutes = divmod(abs(offset), 60)
	sign = '+' if 0 <= offset else '-'
	zone = f'UTC{sign}{hours}' + (f':{minutes:02d}' if minutes else '')
	return (local, f'{local:%Y-%m-%d %H:%M} {zone}')
# @used-by :func:`agent_tools.cleanup_audit.maybe_write_cleanup_manifest()`
# @used-by :meth:`Df.Harness.Cleanup.Scanner.Scanner.run()`
def dfh_maybe_write_cleanup_manifest(result: dict, *, apply: bool, now: datetime, config: dict, linked_fn, log_root=None, project_root=None, env=None) -> None:
	if apply:
		m_path = dfh_write_cleanup_manifest(result, now=now, config=config, linked_fn=linked_fn, log_root=log_root, project_root=project_root, env=env)
		result['audit_manifest'] = str(m_path)
# @used-by :func:`agent_tools.cleanup_audit.record_cleanup_answer_log()`
# @used-by :func:`dfh_run_cleanup_report_cli()`
def dfh_record_cleanup_answer_log(body, *, now=None, log_root=None, config=None, manifest_path=None, project_root=None, env=None, settings_fn=None, linked_fn=None) -> dict[str, Any]:
	from Df.Harness.Cleanup.AuditLogger import AuditLogger
	if not isinstance(body, str) or (not body.strip()):
		raise ValueError('Cleanup answer must not be empty')
	local, timestamp = dfh_istanbul_stamp(now)
	cfg = config if None is not config else (settings_fn() if None is not settings_fn else SettingsLoader().run())
	directory = dfh_resolve_cleanup_log_root(config=cfg, log_root=log_root, settings_fn=settings_fn) / f'{local:%Y/%m}'
	eff_manifest = Path(manifest_path).resolve() if None is not manifest_path and str(manifest_path).strip() else dfh_find_recent_manifest(directory, now or datetime.now(timezone.utc))
	clean_body = strip_leading_metadata_header(df_normalize(body))
	meta = AuditLogger(timestamp=timestamp, project_root=project_root, config=cfg, manifest_path=eff_manifest, env=env).run()
	payload = (render_metadata_header(meta) + clean_body).encode('utf-8')
	target = dfh_create_unique_log_file(directory, local, 'md', payload, linked_fn or (lambda _p: False))
	m_str = posix_path(eff_manifest) if None is not eff_manifest else None
	return {'path': str(target), 'timestamp': timestamp, 'metadata': meta, 'manifest': m_str, 'answer': clean_body, 'log_sha256': hashlib.sha256(payload).hexdigest(), 'body_sha256': hashlib.sha256(clean_body.encode('utf-8')).hexdigest()}
# 2026-12-20 "Stabilize parallel test worker isolation across cleanup locks and canary probes": https://github.com/dmitry-ai/harness/issues/794
# @used-by :meth:`Df.Harness.Cleanup.Scanner.Scanner.run()`
# @used-by :meth:`test_wave1_worker_isolation.Wave1WorkerIsolationTests.test_01_cleanup_lock_scoped_per_workspace_and_preserves_live_upwork()`
def dfh_resolve_cleanup_lock_path(config: dict | None=None) -> Path:
	ws_raw = config.get('workspace_root') if isinstance(config, dict) else None
	ws = Path(ws_raw).resolve() if ws_raw else None
	try:
		live_root = Path(dfh_var_value('UPWORK_ROOT')).resolve()
	except KeyError:
		live_root = None
	if None is ws or (None is not live_root and dfh_path_key(ws) == dfh_path_key(live_root)):
		r = dfh_store_path('cleanup_lock')
	else:
		r = ws / '\ua616/data/cleanup.lock'
	return r
# @used-by :func:`agent_tools.cleanup_audit.resolve_cleanup_log_root()`
# @used-by :func:`dfh_record_cleanup_answer_log()`
# @used-by :func:`dfh_write_cleanup_manifest()`
def dfh_resolve_cleanup_log_root(*, config: dict | None=None, log_root: str | Path | None=None, settings_fn=None) -> Path:
	if None is not log_root and str(log_root).strip():
		r = Path(log_root).absolute()
	else:
		cfg = config if None is not config else (settings_fn() if None is not settings_fn else SettingsLoader().run())
		ws = Path(cfg['workspace_root']).resolve()
		ovr_log = dfh_workspace_override(ws, 'cleanup_log_dir')
		default_log = Path(ovr_log) if ovr_log else ws / str(dfh_store_value('workspace_cleanup_log_rel'))
		r = default_log.absolute()
	return r
# @used-by :meth:`Df.Harness.Cleanup.AuditLogger.AuditLogger.run()`
def dfh_resolve_meta_root(project_root: str | Path | None, config: dict | None) -> Path:
	if None is not project_root and str(project_root).strip():
		r = Path(project_root).resolve()
	elif isinstance(config, dict) and config.get('workspace_root'):
		r = Path(config['workspace_root']).resolve()
	else:
		r = Path.cwd().resolve()
	return r
# @used-by :func:`agent_tools.cleanup_audit.run_cleanup_report_cli()`
def dfh_run_cleanup_report_cli(args, *, record_fn=None) -> dict[str, Any]:
	from Df.Harness.lib.cli_input import dfh_read_input_bytes, dfh_verify_scratch_input_path
	source_path = getattr(args, 'answer_file', None) or getattr(args, 'answer', '-')
	proj_raw = getattr(args, 'project', None)
	proj_root = Path(proj_raw).resolve() if None is not proj_raw and str(proj_raw).strip() else Path.cwd().resolve()
	consume = bool(getattr(args, 'consume_input', False)) and '-' != str(source_path)
	target_scratch = dfh_verify_scratch_input_path(proj_root, source_path) if consume else None
	raw_bytes = dfh_read_input_bytes(source_path)
	rec = record_fn if None is not record_fn else dfh_record_cleanup_answer_log
	res = rec(raw_bytes.decode('utf-8'), manifest_path=getattr(args, 'manifest', None), project_root=proj_root)
	if None is not target_scratch and target_scratch.exists() and target_scratch.read_bytes() == raw_bytes:
		target_scratch.unlink()
		res['consumed_input'] = str(target_scratch)
	return res
# @used-by :func:`agent_tools.cleanup_audit.write_cleanup_manifest()`
# @used-by :func:`dfh_maybe_write_cleanup_manifest()`
def dfh_write_cleanup_manifest(result: dict, *, now: datetime, config: dict, linked_fn, log_root=None, project_root=None, env=None) -> Path:
	from Df.Harness.Cleanup.AuditLogger import AuditLogger
	local, timestamp = dfh_istanbul_stamp(now)
	meta = AuditLogger(timestamp=timestamp, project_root=project_root, config=config, env=env).run()
	manifest = dfh_build_manifest_payload(result, now, timestamp, meta)
	payload = (json.dumps(manifest, ensure_ascii=False, indent='\t') + '\n').encode('utf-8')
	root = dfh_resolve_cleanup_log_root(config=config, log_root=log_root)
	return dfh_create_unique_log_file(root / f'{local:%Y/%m}', local, 'json', payload, linked_fn)
