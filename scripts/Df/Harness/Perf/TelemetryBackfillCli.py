# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement backfill-telemetry CLI and clean ephemeral artifacts in H.Meta": https://github.com/dmitry-ai/harness/issues/813
from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any
# 2026-12-28
# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1143
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
from Df.Harness.Runtime.SettingsLoader import SettingsLoader
from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
from Df.Harness.lib.path_resolve import dfh_project_paths
import json
import os
class TelemetryBackfillCli:
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_backfill_telemetry()`
	# @used-by tests/121–140/124.py::T124::t8
	# @used-by tests/141–160/155.py::T155::t11
	def __init__(self, project: str | Path, *, dry_run: bool=False, limit: int=0, timing_store: str | Path | None=None, model_pricing: Mapping[str, Any] | None=None) -> None:
		self.__pp = dfh_project_paths(project, exact_root=True)
		self.__dry_run = bool(dry_run)
		self.__limit = max(0, int(limit or 0))
		self.__timing_store = Path(timing_store).resolve() if None is not timing_store else None
		self.__pricing = dict(model_pricing) if isinstance(model_pricing, Mapping) else None
	# @used-by :meth:`TelemetryBackfillCli.run()`
	def __build_turn_bundle(self, loaded: Mapping[str, Any], t_dir: Path, prev: Mapping[str, Any], intervals: list[dict[str, Any]], hook_idx: Mapping[str, list[tuple[float, dict[str, Any]]]], pricing: Mapping[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
		it, rows, started, completed = (loaded['meta'], loaded['rows'], loaded['started_at'], loaded['completed_at'])
		if (not rows) and isinstance(prev.get('step_count'), int) and 0 < prev['step_count']:
			metric, timeline, incs = (dict(prev), self.__existing_timeline(t_dir, prev), [])
			ov_m, _, _ = TelemetryDigestWriter.build_digest_from_rows([], turn_key=it['turn_key'], conversation_id=it['conversation_id'], platform=it['platform'], phase=it['phase'], started_at=started, completed_at=completed, existing_metrics=intervals)
			metric.update({'concurrent_turn_keys': ov_m['concurrent_turn_keys'], 'concurrent_turns': ov_m['concurrent_turns']})
		else:
			q_start = prev.get('quota_start') if isinstance(prev.get('quota_start'), Mapping) else it.get('quota_start')
			q_end = prev.get('quota_end') if isinstance(prev.get('quota_end'), Mapping) else None
			metric, timeline, incs = TelemetryDigestWriter.build_digest_from_rows(rows, turn_key=it['turn_key'], conversation_id=it['conversation_id'], platform=it['platform'], phase=it['phase'], started_at=started, completed_at=completed, quota_start=q_start, quota_end=q_end, model_pricing=pricing, existing_metrics=intervals)
		h_sum, h_incs = self.__match_hooks(hook_idx, it, started, completed)
		eff_hooks = h_sum if None is not h_sum else (prev.get('hooks') if isinstance(prev.get('hooks'), Mapping) else None)
		if None is not eff_hooks:
			metric['hooks'] = dict(eff_hooks)
		return (metric, timeline, [*incs, *h_incs])
	# @used-by :meth:`TelemetryBackfillCli.run()`
	def __hook_index(self) -> dict[str, list[tuple[float, dict[str, Any]]]]:
		out: dict[str, list[tuple[float, dict[str, Any]]]] = {}
		try:
			records = HookTimingLogRepository(self.__timing_store).query()
		except (KeyError, OSError, ValueError):
			records = []
		for rec in records:
			cid, ts = (str(rec.get('conversation_id') or '').strip().lower(), self.__parse_iso(rec.get('ts')))
			if cid and None is not ts:
				out.setdefault(cid, []).append((ts, rec))
		return out
	# @used-by :meth:`TelemetryBackfillCli.run()`
	def __load_target_entries(self, target: list[dict[str, Any]], existing_map: Mapping[tuple[str, str], Mapping[str, Any]]) -> list[dict[str, Any]]:
		loaded: list[dict[str, Any]] = []
		for it in target:
			rows = self.__load_rows_for_state(it['state'])
			prev = existing_map.get((it['turn_key'], it['phase'])) or {}
			started = it['started_at'] or (self.__row_ts(rows[0]) if rows else None) or prev.get('started_at')
			completed = it['completed_at'] or (self.__row_ts(rows[-1]) if rows else None) or prev.get('completed_at')
			loaded.append({'completed_at': completed, 'meta': it, 'prev': prev, 'rows': rows, 'started_at': started})
		return loaded
	# @used-by :meth:`TelemetryBackfillCli.run()`
	def __load_turn_metas(self) -> list[dict[str, Any]]:
		t_dir = self.__pp.turns_dir if self.__pp.has_explicit_path('turns_dir') else (self.__pp.data_dir / 'turns')
		items: list[dict[str, Any]] = []
		if t_dir.is_dir():
			for entry in sorted(t_dir.iterdir(), key=lambda p: p.name):
				st = self.__read_turn_state(entry)
				meta = self.__normalize_turn_meta(entry, st) if None is not st else None
				if None is not meta:
					items.append(meta)
		items.sort(key=lambda it: (str(it['started_at'] or ''), it['turn_key']))
		return items
	# @used-by :meth:`TelemetryBackfillCli.__build_turn_bundle()`
	def __match_hooks(self, hook_idx: Mapping[str, list[tuple[float, dict[str, Any]]]], item: Mapping[str, Any], started: str | None, completed: str | None) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
		cid = str(item.get('conversation_id') or '').strip().lower()
		t0, t1 = (self.__parse_iso(started), self.__parse_iso(completed))
		matched = [rec for ts, rec in hook_idx.get(cid, ()) if (None is t0 or ts >= t0) and (None is t1 or ts <= t1)] if cid and (None is not t0 or None is not t1) else []
		if not matched:
			r: tuple[dict[str, Any] | None, list[dict[str, Any]]] = (None, [])
		else:
			sm = HookTimingLogRepository.summarize(matched)
			summary = {'count': sm['total_count'], 'total_ms': sm['total_ms'], 'total_s': sm['total_s']}
			incs = [{'schema_version': TelemetryDigestWriter.SCHEMA_VERSION, 'turn_key': item['turn_key'], 'conversation_id': item['conversation_id'], 'phase': item['phase'], 'step_index': f'hook-{i}', 'timestamp': rec.get('ts'), 'exit_code': None, 'tail': f"{rec.get('script')}:{rec.get('decision')}: {rec.get('detail') or ''}"[:TelemetryDigestWriter.MAX_INCIDENT_BYTES]} for i, rec in enumerate(matched) if str(rec.get('decision') or '') in HookTimingLogRepository.DIAGNOSTIC_DECISIONS]
			r = (summary, incs)
		return r
	# @used-by :meth:`TelemetryBackfillCli.run()`
	def __resolve_pricing(self) -> Mapping[str, Any]:
		if None is not self.__pricing:
			r: Mapping[str, Any] = self.__pricing
		else:
			try:
				cfg = SettingsLoader().run()
				r = cfg.get('model_pricing') if isinstance(cfg, Mapping) and isinstance(cfg.get('model_pricing'), Mapping) else {}
			except (OSError, ValueError):
				r = {}
		return r
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_backfill_telemetry()`
	# @used-by tests/121–140/124.py::T124::t8
	# @used-by tests/141–160/155.py::T155::t11
	def run(self) -> dict[str, Any]:
		t_dir, all_metas, hook_idx, pricing = (TelemetryDigestWriter.telemetry_dir(self.__pp.root), self.__load_turn_metas(), self.__hook_index(), self.__resolve_pricing())
		existing = TelemetryDigestWriter.read_metrics(t_dir)
		existing_map = {(str(m.get('turn_key') or ''), str(m.get('phase') or '')): m for m in existing}
		target = all_metas[:self.__limit] if 0 < self.__limit else all_metas
		loaded = self.__load_target_entries(target, existing_map)
		intervals = [*({'turn_key': it['turn_key'], 'phase': it['phase'], 'started_at': it['started_at'], 'completed_at': it['completed_at']} for it in all_metas), *existing, *({'turn_key': ld['meta']['turn_key'], 'phase': ld['meta']['phase'], 'started_at': ld['started_at'], 'completed_at': ld['completed_at']} for ld in loaded)]
		written, total_incs = (0, 0)
		for ld in loaded:
			metric, timeline, all_incs = self.__build_turn_bundle(ld, t_dir, ld['prev'], intervals, hook_idx, pricing)
			total_incs += len(all_incs)
			if not self.__dry_run:
				TelemetryDigestWriter.write_bundle(t_dir, metric, timeline, all_incs)
				written += 1
		return {'valid': True, 'dry_run': self.__dry_run, 'processed_turns': len(loaded), 'written_turns': written, 'incidents_count': total_incs, 'telemetry_dir': str(t_dir)}
	# @used-by :meth:`TelemetryBackfillCli.__build_turn_bundle()`
	@staticmethod
	def __existing_timeline(t_dir: Path, prev: Mapping[str, Any]) -> list[dict[str, Any]]:
		rel = str(prev.get('timeline_file') or '').strip()
		return TelemetryBackfillCli.__parse_jsonl_lines(TelemetryBackfillCli.__read_lines(t_dir / rel)) if rel else []
	# 2026-12-29
	# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
	# https://github.com/dmitry-ai/harness/issues/1222
	# @used-by :meth:`TelemetryBackfillCli.__load_rows_for_state()`
	@classmethod
	def __load_jsonl_rows(cls, src: str, plat: str, start: int, end_i: int | None) -> list[dict[str, Any]]:
		lines = cls.__read_lines(Path(src))
		if 'codex' == plat:
			r = cls.__parse_jsonl_lines(lines[max(0, start):(None if None is end_i else end_i + 1)])
		else:
			r = [obj for obj in cls.__parse_jsonl_lines(lines) if isinstance(obj.get('step_index'), int) and obj['step_index'] >= start and (None is end_i or obj['step_index'] <= end_i)]
		return r
	# @used-by :meth:`TelemetryBackfillCli.__load_target_entries()`
	# @used-by tests/121–140/124.py::T124::t9
	@classmethod
	def __load_rows_for_state(cls, st: Mapping[str, Any]) -> list[dict[str, Any]]:
		deliv = st.get('delivery') if isinstance(st.get('delivery'), Mapping) else {}
		plat = str(st.get('platform') or 'antigravity').strip().lower()
		# 2026-12-29
		# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
		# https://github.com/dmitry-ai/harness/issues/1222
		src = str(deliv.get('source_file') or st.get('source_file') or (st.get('native_backend') if 'opencode' == plat else '') or '').strip()
		start = st['native_start_step'] if isinstance(st.get('native_start_step'), int) else 0
		end_i = next((deliv[k] for k in ('completion_step', 'final_step') if isinstance(deliv.get(k), int)), None)
		if not src:
			r: list[dict[str, Any]] = []
		elif 'opencode' == plat or Path(src).suffix.lower() in ('.db', '.sqlite', '.sqlite3'):
			from Df.Harness.Platform.OpenCode.TurnTelemetryReader import TurnTelemetryReader
			r = TurnTelemetryReader.load_rows(Path(src), str(st.get('conversation_id') or '').strip(), start_step=start, end_step=end_i)
		else:
			r = cls.__load_jsonl_rows(src, plat, start, end_i)
		return r
	# @used-by :meth:`TelemetryBackfillCli.__load_turn_metas()`
	@classmethod
	def __normalize_turn_meta(cls, entry: Path, st: Mapping[str, Any]) -> dict[str, Any] | None:
		deliv = st.get('delivery') if isinstance(st.get('delivery'), Mapping) else {}
		prep = st.get('prepared') if isinstance(st.get('prepared'), Mapping) else {}
		phase = cls.__resolve_phase(str(st.get('status') or '').strip().lower(), deliv, prep)
		if None is phase:
			r: dict[str, Any] | None = None
		else:
			q_start = st.get('quota_start') if isinstance(st.get('quota_start'), Mapping) else None
			started = st.get('request_timestamp') or st.get('created_at')
			completed = deliv.get('delivered_completed_at') if 'delivered' == phase else None
			r = {'completed_at': completed, 'conversation_id': str(st.get('conversation_id') or '').strip(), 'phase': phase, 'platform': str(st.get('platform') or 'antigravity').strip().lower(), 'quota_start': q_start, 'started_at': started, 'state': st, 'turn_key': str(st.get('key') or entry.stem).strip()}
		return r
	# @used-by :meth:`TelemetryBackfillCli.__hook_index()`
	# @used-by :meth:`TelemetryBackfillCli.__match_hooks()`
	@staticmethod
	def __parse_iso(raw: Any) -> float | None:
		try:
			r: float | None = datetime.fromisoformat(raw.strip().replace('Z', '+00:00')).timestamp() if isinstance(raw, str) and raw.strip() else None
		except ValueError:
			r = None
		return r
	# @used-by :meth:`TelemetryBackfillCli.__existing_timeline()`
	# @used-by :meth:`TelemetryBackfillCli.__load_jsonl_rows()`
	@staticmethod
	def __parse_jsonl_lines(lines: list[str]) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		for ln in lines:
			if ln.strip():
				try:
					obj = json.loads(ln)
					if isinstance(obj, dict):
						out.append(obj)
				except ValueError:
					continue
		return out
	# @used-by :meth:`TelemetryBackfillCli.__existing_timeline()`
	# @used-by :meth:`TelemetryBackfillCli.__load_jsonl_rows()`
	# @used-by tests/101–120/102.py::T102::t6
	@staticmethod
	def __read_lines(path: Path) -> list[str]:
		# 2026-12-28
		# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
		# https://github.com/dmitry-ai/harness/issues/1143
		return JsonlLineCodec.read_lines(path)
	# @used-by :meth:`TelemetryBackfillCli.__load_turn_metas()`
	@staticmethod
	def __read_turn_state(entry: Path) -> dict[str, Any] | None:
		name = entry.name
		r: dict[str, Any] | None = None
		if name.endswith('.json') and (not any((name.endswith(s) for s in AUX_TURN_SUFFIXES))) and (not os.path.islink(entry)) and entry.is_file():
			try:
				obj = json.loads(entry.read_text(encoding='utf-8'))
				r = obj if isinstance(obj, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`TelemetryBackfillCli.__normalize_turn_meta()`
	@staticmethod
	def __resolve_phase(status: str, deliv: Mapping[str, Any], prep: Mapping[str, Any]) -> str | None:
		if status in ('open', 'abandoned', 'conflict', 'handed_off'):
			r: str | None = None
		elif ('delivered' == status or ((not status) and deliv)) and False is not deliv.get('verified'):
			r = 'delivered'
		elif 'prepared' == status or ((not status) and prep):
			r = 'prepared'
		else:
			r = None
		return r
	# @used-by :meth:`TelemetryBackfillCli.__load_target_entries()`
	@staticmethod
	def __row_ts(row: Mapping[str, Any]) -> str | None:
		raw = row.get('created_at') or row.get('timestamp')
		return raw.strip() if isinstance(raw, str) and raw.strip() else None