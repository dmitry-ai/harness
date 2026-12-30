# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement two-phase TelemetryDigestWriter under telemetry directory": https://github.com/dmitry-ai/harness/issues/812
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-28
# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1143
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
# 2026-12-29
# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
# https://github.com/dmitry-ai/harness/issues/1290
from Df.Harness.Perf.ModelPricingMatcher import ModelPricingMatcher
from Df.Harness.lib.path_resolve import dfh_project_paths
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import re
class TelemetryDigestWriter:
	INCIDENTS_FILENAME = 'turn-incidents.jsonl'
	LARGE_READ_BYTES = 20480
	MAX_INCIDENT_BYTES = 4096
	MAX_TARGET_CHARS = 240
	METRICS_FILENAME = 'turn-metrics.jsonl'
	SCHEMA_VERSION = 1
	TELEMETRY_SUBDIR = 'telemetry'
	TIMELINES_SUBDIR = 'timelines'
	__BASH_HEREDOC_RE = re.compile(r'\bbash\b[^\n]*<<|<<-?\s*[\'"]?\w+[\'"]?[^\n]*\bbash\b', re.I)
	__EXIT_CODE_RE = re.compile(r'Command exited with code (\d+)\b')
	__INCIDENT_RE = re.compile(r'Command exited with code [1-9]\d*|Encountered error in step execution|PreToolUse[^\n]*deny|"decision"\s*:\s*"deny"', re.I)
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__TARGET_KEYS = ('Path', 'AbsolutePath', 'path', 'CommandLine', 'command')
	# @used-by :meth:`TelemetryDigestWriter.build_digest_from_rows()`
	@classmethod
	def __compute_overlap(cls, turn_key: str, started_at: str | None, completed_at: str | None, existing: Sequence[Mapping[str, Any]]) -> list[str]:
		t0, t1 = (cls.__parse_iso(started_at), cls.__parse_iso(completed_at))
		found: set[str] = set()
		if None is not t0:
			end0, by_key = (t1 if None is not t1 else t0, {})
			for item in existing:
				other = str(item.get('turn_key') or '').strip()
				if other and other != turn_key and (other not in by_key or 'delivered' == item.get('phase') or None is by_key[other].get('completed_at')):
					by_key[other] = item
			for other, item in by_key.items():
				o0, o1 = (cls.__parse_iso(item.get('started_at')), cls.__parse_iso(item.get('completed_at')))
				o_end = o1 if None is not o1 else o0
				if None is not o0 and o0 <= end0 and t0 <= o_end:
					found.add(other)
		return sorted(found)
	# @used-by :meth:`TelemetryDigestWriter.build_digest_from_rows()`
	@staticmethod
	def __compute_quota_delta(q_start: Mapping[str, Any] | None, q_end: Mapping[str, Any] | None) -> dict[str, float] | None:
		b0 = q_start.get('buckets') if isinstance(q_start, Mapping) else None
		b1 = q_end.get('buckets') if isinstance(q_end, Mapping) else None
		delta: dict[str, float] = {}
		if isinstance(b0, Mapping) and isinstance(b1, Mapping):
			for bid in sorted(set(b0) & set(b1)):
				f0 = b0[bid].get('remaining_fraction') if isinstance(b0[bid], Mapping) else None
				f1 = b1[bid].get('remaining_fraction') if isinstance(b1[bid], Mapping) else None
				if isinstance(f0, (int, float)) and isinstance(f1, (int, float)):
					delta[f'{bid}_pct'] = round((float(f0) - float(f1)) * 100.0, 4)
		return delta or None
	# @used-by :meth:`TelemetryDigestWriter.build_digest_from_rows()`
	@staticmethod
	def __compute_usd_per_pct(usd: float | None, q_delta: Mapping[str, float] | None) -> float | None:
		pos = {str(k).lower(): float(v) for k, v in sorted(q_delta.items()) if isinstance(v, (int, float)) and 0.0 < float(v)} if None is not usd and isinstance(q_delta, Mapping) else {}
		pct = pos.get('gemini-5h_pct') or next((v for k, v in pos.items() if '5h' in k), None) or pos.get('gemini-weekly_pct') or next((v for k, v in pos.items() if 'weekly' in k), None)
		return round(float(usd) / pct, 4) if None is not usd and None is not pct else None
	# @used-by :meth:`TelemetryDigestWriter.__scan_planner_calls()`
	@classmethod
	def __first_target(cls, args: Mapping[str, Any]) -> str:
		return next((val.strip()[:cls.MAX_TARGET_CHARS] for k in cls.__TARGET_KEYS if isinstance((val := args.get(k)), str) and val.strip()), '')
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`TelemetryDigestWriter.write_bundle()`
	@classmethod
	def __is_freestyle_from_turns_dir(cls, turns_dir: Path, metric: Mapping[str, Any]) -> bool:
		r, tk, cid = (False, str(metric.get('turn_key') or '').strip(), str(metric.get('conversation_id') or '').strip())
		if turns_dir.is_dir() and (tk or cid):
			st_p = turns_dir / f'{tk}.json' if tk else None
			val = cls.__parse_json_dict(st_p.read_text(encoding='utf-8')) if None is not st_p and st_p.is_file() else {}
			r = cls.__is_freestyle_state(turns_dir, cid, {}, val or {})
		return r
	# 2026-12-30
	# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
	# https://github.com/dmitry-ai/harness/issues/1307
	# @used-by :meth:`TelemetryDigestWriter.__is_freestyle_from_turns_dir()`
	# @used-by :meth:`TelemetryDigestWriter.__record_phase()`
	@staticmethod
	def __is_freestyle_state(turns_dir: Path, cid: str, turn: Mapping[str, Any], value: Mapping[str, Any]) -> bool:
		deliv = value.get('delivery') if isinstance(value.get('delivery'), Mapping) else {}
		# 2026-12-30
		# "Wire analytical_mode charter and journal provenance into turn lifecycle":
		# https://github.com/dmitry-ai/harness/issues/1342
		provs = (value.get('completion_provenance'), deliv.get('completion_provenance'))
		if any((p in ('emergency_mode', 'stop_gate_emergency_capture') for p in provs)):
			r = False
		elif any((p in ('analytical_mode', 'freestyle_mode') for p in provs)) or (isinstance(ap := value.get('aspect_policy'), Mapping) and isinstance(ps := ap.get('presets'), (list, tuple, set, frozenset)) and 'freestyle' in ps):
			r = True
		else:
			from Df.Harness.Gate.FreestyleCompletionSpecification import FreestyleCompletionSpecification
			r = None is not FreestyleCompletionSpecification.completion_provenance_for(turns_dir, cid, FreestyleCompletionSpecification.resolve_turn_step(turn, value), value)
		return r
	# @used-by :meth:`TelemetryDigestWriter.__scan_planner_calls()`
	@classmethod
	def __is_large_full_read(cls, name: str, args: Mapping[str, Any], nxt: Mapping[str, Any] | None) -> bool:
		is_full = name.endswith('read_file') and 'StartLine' not in args and 'EndLine' not in args
		return is_full and isinstance(nxt, Mapping) and 'GENERIC' == nxt.get('type') and cls.LARGE_READ_BYTES < len(str(nxt.get('content') or '').encode('utf-8'))
	# @used-by :meth:`TelemetryDigestWriter.normalize_quota_snapshot()`
	@staticmethod
	def __iter_quota_buckets(raw: Mapping[str, Any]) -> list[Mapping[str, Any]]:
		summary = raw.get('quota_summary') if isinstance(raw.get('quota_summary'), Mapping) else raw
		resp = summary.get('response') if isinstance(summary.get('response'), Mapping) else (summary.get('quotaSummary') if isinstance(summary.get('quotaSummary'), Mapping) else summary)
		groups = [g for g in (resp.get('groups') or ()) if isinstance(g, Mapping)]
		return [b for src in (resp, *groups) for b in (src.get('buckets') or ()) if isinstance(b, Mapping)]
	# @used-by :meth:`TelemetryDigestWriter.__record_phase()`
	@classmethod
	def __load_turn_rows(cls, native: Mapping[str, Any], turn: Mapping[str, Any]) -> list[dict[str, Any]]:
		src, plat = (str(native.get('source_file') or '').strip(), str(native.get('platform') or '').strip().lower())
		start, end_i = cls.__turn_step_bounds(turn)
		# 2026-12-29
		# "Add OpenCode TurnTelemetryReader for digest and backfill pipelines":
		# https://github.com/dmitry-ai/harness/issues/1222
		if not src:
			r: list[dict[str, Any]] = []
		elif 'opencode' == plat or Path(src).suffix.lower() in ('.db', '.sqlite', '.sqlite3'):
			from Df.Harness.Platform.OpenCode.TurnTelemetryReader import TurnTelemetryReader
			r = TurnTelemetryReader.load_rows(Path(src), str(native.get('conversation_id') or '').strip(), start_step=start, end_step=end_i)
		elif 'codex' == plat:
			stop = None if None is end_i else end_i + 1
			r = cls.__parse_lines(JsonlLineCodec.read_lines(Path(src))[max(0, start):stop])
		else:
			r = [obj for obj in cls.__read_jsonl_file(Path(src)) if cls.__step_in_range(obj, start, end_i)]
		return r
	# @used-by :meth:`TelemetryDigestWriter.__scan_planner_calls()`
	@classmethod
	def __parse_args(cls, raw: Any) -> Mapping[str, Any]:
		return raw if isinstance(raw, Mapping) else (cls.__parse_json_dict(raw) or {} if isinstance(raw, str) and raw.strip() else {})
	# @used-by :meth:`TelemetryDigestWriter.__compute_overlap()`
	# @used-by :meth:`TelemetryDigestWriter.build_digest_from_rows()`
	@staticmethod
	def __parse_iso(raw: Any) -> float | None:
		try:
			r: float | None = datetime.fromisoformat(raw.strip().replace('Z', '+00:00')).timestamp() if isinstance(raw, str) and raw.strip() else None
		except ValueError:
			r = None
		return r
	# @used-by :meth:`TelemetryDigestWriter.__is_freestyle_from_turns_dir()`
	# @used-by :meth:`TelemetryDigestWriter.__parse_args()`
	# @used-by :meth:`TelemetryDigestWriter.__parse_lines()`
	@staticmethod
	def __parse_json_dict(line: str) -> dict[str, Any] | None:
		try:
			obj = json.loads(line)
			r: dict[str, Any] | None = obj if isinstance(obj, dict) else None
		except ValueError:
			r = None
		return r
	# @used-by :meth:`TelemetryDigestWriter.__load_turn_rows()`
	# @used-by :meth:`TelemetryDigestWriter.__read_jsonl_file()`
	@classmethod
	def __parse_lines(cls, lines: Sequence[str]) -> list[dict[str, Any]]:
		return [obj for ln in lines if ln.strip() and None is not (obj := cls.__parse_json_dict(ln))]
	# @used-by :meth:`TelemetryDigestWriter.__record_phase()`
	# @used-by :meth:`TelemetryDigestWriter.capture_begin_quota()`
	@classmethod
	def __query_quota(cls, native: Mapping[str, Any], ops: Mapping[str, Any]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if 'antigravity' == str(native.get('platform') or '').strip().lower():
			try:
				from Df.Harness.Platform.Antigravity.DaemonQuotaClient import DaemonQuotaClient
				q_fn = ops.get('quota_query') or (lambda: DaemonQuotaClient(backend=native.get('native_backend'), instance=native.get('instance'), timeout=0.8).run())
				r = cls.normalize_quota_snapshot(q_fn())
			except (ImportError, OSError, RuntimeError, ValueError):
				r = None
		return r
	# @used-by :meth:`TelemetryDigestWriter.__load_turn_rows()`
	# @used-by :meth:`TelemetryDigestWriter.__upsert_jsonl()`
	# @used-by :meth:`TelemetryDigestWriter.read_metrics()`
	@classmethod
	def __read_jsonl_file(cls, path: Path) -> list[dict[str, Any]]:
		# 2026-12-28
		# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
		# https://github.com/dmitry-ai/harness/issues/1143
		return cls.__parse_lines(JsonlLineCodec.read_lines(path))
	# @used-by :meth:`TelemetryDigestWriter.record_delivered()`
	# @used-by :meth:`TelemetryDigestWriter.record_prepared()`
	@classmethod
	def __record_phase(cls, root: Path, native: Mapping[str, Any], turn: Mapping[str, Any], value: Mapping[str, Any], *, phase: str, ops: Mapping[str, Any] | None) -> dict[str, Any] | None:
		eff_ops, r = (ops or {}, None)
		try:
			t_dir, rows = (cls.telemetry_dir(root), cls.__load_turn_rows(native, turn))
			tk, cid = (str(value.get('key') or turn.get('turn_id') or '').strip(), str(native.get('conversation_id') or value.get('conversation_id') or '').strip())
			plat = str(native.get('platform') or value.get('platform') or 'unknown').strip()
			started = turn.get('request_timestamp') or (rows[0].get('created_at') if rows else None)
			deliv_at = (value.get('delivery') or {}).get('delivered_completed_at') if isinstance(value.get('delivery'), Mapping) else None
			completed = deliv_at or turn.get('response_timestamp') or (rows[-1].get('created_at') if rows else None)
			q_start = value.get('quota_start') if isinstance(value.get('quota_start'), Mapping) else None
			q_end = cls.__query_quota(native, eff_ops) if 'delivered' == phase else None
			# 2026-12-29
			# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
			# https://github.com/dmitry-ai/harness/issues/1290
			metric, timeline, incidents = cls.build_digest_from_rows(rows, turn_key=tk, conversation_id=cid, platform=plat, phase=phase, started_at=started, completed_at=completed, quota_start=q_start, quota_end=q_end, model_pricing=ModelPricingMatcher.load_pricing(eff_ops), existing_metrics=cls.read_metrics(t_dir))
			# 2026-12-30
			# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
			# https://github.com/dmitry-ai/harness/issues/1307
			metric['freestyle'] = cls.__is_freestyle_state(dfh_project_paths(root, exact_root=True).turns_dir, cid, turn, value)
			cls.write_bundle(t_dir, metric, timeline, incidents)
			r = metric
		except (OSError, ValueError):
			r = None
		return r
	# @used-by :meth:`TelemetryDigestWriter.build_digest_from_rows()`
	# @used-by :meth:`TelemetryDigestWriter.write_bundle()`
	@classmethod
	def __safe_key(cls, raw: str) -> str:
		return cls.__SAFE_KEY_RE.sub('_', str(raw or '').strip()).strip('_') or 'turn'
	# @used-by :meth:`TelemetryDigestWriter.__scan_row()`
	@classmethod
	def __scan_generic_row(cls, row: Mapping[str, Any], entry: dict[str, Any], turn_key: str, cid: str, phase: str, state: dict[str, Any]) -> None:
		content = str(row.get('content') or '')
		m_rc = cls.__EXIT_CODE_RE.search(content)
		rc = int(m_rc.group(1)) if None is not m_rc else None
		if None is not rc:
			entry['exit_code'] = rc
		if cls.__INCIDENT_RE.search(content):
			raw = content.encode('utf-8')
			tail = content if len(raw) <= cls.MAX_INCIDENT_BYTES else raw[-cls.MAX_INCIDENT_BYTES:].decode('utf-8', errors='ignore')
			state['incidents'].append({'schema_version': cls.SCHEMA_VERSION, 'turn_key': turn_key, 'conversation_id': cid, 'phase': phase, 'step_index': entry['step_index'], 'timestamp': entry['timestamp'], 'exit_code': rc, 'tail': tail})
	# @used-by :meth:`TelemetryDigestWriter.__scan_planner_row()`
	@classmethod
	def __scan_planner_calls(cls, idx: int, calls: Sequence[Mapping[str, Any]], rows: Sequence[Mapping[str, Any]]) -> tuple[list[str], list[str], int, int]:
		tools, targets, large_reads, heredocs = ([], [], 0, 0)
		for pos, call in enumerate(calls):
			name, args = (str(call.get('name') or '').strip(), cls.__parse_args(call.get('args')))
			if name:
				tools.append(name)
			tgt = cls.__first_target(args)
			if tgt:
				targets.append(tgt)
			nxt = rows[idx + 1 + pos] if idx + 1 + pos < len(rows) else None
			if cls.__is_large_full_read(name, args, nxt):
				large_reads += 1
			if name.endswith('run_command') and cls.__BASH_HEREDOC_RE.search(str(args.get('CommandLine') or args.get('command') or '')):
				heredocs += 1
		return (tools, targets, large_reads, heredocs)
	# @used-by :meth:`TelemetryDigestWriter.__scan_row()`
	@classmethod
	def __scan_planner_row(cls, idx: int, row: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], state: dict[str, Any], entry: dict[str, Any]) -> None:
		model = str(row.get('model') or 'unknown')
		entry['model'] = model
		state['models'][model] = state['models'].get(model, 0) + 1
		cls.__scan_planner_tokens(row, model, state, entry)
		tools, targets, l_reads, heredocs = cls.__scan_planner_calls(idx, [c for c in (row.get('tool_calls') or ()) if isinstance(c, Mapping)], rows)
		state['full_file_reads_over_20kb'] += l_reads
		state['bash_heredoc_calls'] += heredocs
		entry.update({k: v for k, v in (('tools', tools), ('targets', targets), ('full_file_reads_over_20kb', l_reads), ('bash_heredoc_calls', heredocs)) if v})
	# @used-by :meth:`TelemetryDigestWriter.__scan_planner_row()`
	@staticmethod
	def __scan_planner_tokens(row: Mapping[str, Any], model: str, state: dict[str, Any], entry: dict[str, Any]) -> None:
		vals = {k: row[k] if isinstance(row.get(k), int) else 0 for k in ('input_tokens', 'cache_read_tokens', 'output_tokens', 'thinking_tokens')}
		entry.update({k: vals[k] for k in ('input_tokens', 'cache_read_tokens', 'output_tokens') if isinstance(row.get(k), int)})
		toks, mt = (state['tokens'], state['model_tokens'].setdefault(model, {'input': 0, 'cache_read': 0, 'output': 0, 'thinking': 0}))
		toks['peak_context_tokens'] = max(toks['peak_context_tokens'], vals['input_tokens'] + vals['cache_read_tokens'])
		for tk, mk, rk in (('fresh_input_tokens', 'input', 'input_tokens'), ('cache_read_tokens', 'cache_read', 'cache_read_tokens'), ('output_tokens', 'output', 'output_tokens'), ('thinking_tokens', 'thinking', 'thinking_tokens')):
			toks[tk] += vals[rk]
			mt[mk] += vals[rk]
	# @used-by :meth:`TelemetryDigestWriter.build_digest_from_rows()`
	@classmethod
	def __scan_row(cls, idx: int, row: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], turn_key: str, cid: str, phase: str, state: dict[str, Any]) -> dict[str, Any]:
		rtype = str(row.get('type') or '')
		entry: dict[str, Any] = {'step_index': row.get('step_index', idx), 'timestamp': row.get('created_at') or row.get('timestamp'), 'type': rtype}
		if 'PLANNER_RESPONSE' == rtype:
			cls.__scan_planner_row(idx, row, rows, state, entry)
		elif 'GENERIC' == rtype:
			cls.__scan_generic_row(row, entry, turn_key, cid, phase, state)
		return entry
	# @used-by :meth:`TelemetryDigestWriter.__load_turn_rows()`
	@staticmethod
	def __step_in_range(obj: Mapping[str, Any], start: int, end_i: int | None) -> bool:
		idx = obj.get('step_index')
		return isinstance(idx, int) and idx >= start and (None is end_i or idx <= end_i)
	# @used-by :meth:`TelemetryDigestWriter.__load_turn_rows()`
	@staticmethod
	def __turn_step_bounds(turn: Mapping[str, Any]) -> tuple[int, int | None]:
		raw_s = turn.get('start_step')
		start = raw_s if isinstance(raw_s, int) else 0
		end_i = next((turn[k] for k in ('completion_step', 'final_step') if isinstance(turn.get(k), int)), None)
		return (start, end_i)
	# @used-by :meth:`TelemetryDigestWriter.write_bundle()`
	@classmethod
	def __upsert_jsonl(cls, path: Path, items: Sequence[Mapping[str, Any]], key_fn: Callable[[Mapping[str, Any]], tuple[Any, ...]]) -> None:
		existing = cls.__read_jsonl_file(path)
		idx_map = {key_fn(row): i for i, row in enumerate(existing)}
		for item in items:
			k = key_fn(item)
			if k in idx_map:
				existing[idx_map[k]] = dict(item)
			else:
				idx_map[k] = len(existing)
				existing.append(dict(item))
		dfh_replace_bytes(path, ('\n'.join((json.dumps(row, ensure_ascii=False, sort_keys=True) for row in existing)) + ('\n' if existing else '')).encode('utf-8'))
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__build_turn_bundle()`
	# @used-by :meth:`TelemetryDigestWriter.__record_phase()`
	# @used-by tests/141–160/148.py::T148::t3
	# @used-by tests/141–160/148.py::T148::t4
	# @used-by tests/141–160/149.py::T149::t2
	# @used-by tests/141–160/155.py
	# @used-by tests/141–160/155.py::T155::t7
	@classmethod
	def build_digest_from_rows(cls, rows: Sequence[Mapping[str, Any]], *, turn_key: str, conversation_id: str, platform: str, phase: str, started_at: str | None=None, completed_at: str | None=None, quota_start: Mapping[str, Any] | None=None, quota_end: Mapping[str, Any] | None=None, model_pricing: Mapping[str, Any] | None=None, existing_metrics: Sequence[Mapping[str, Any]]=()) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
		state: dict[str, Any] = {'bash_heredoc_calls': 0, 'full_file_reads_over_20kb': 0, 'incidents': [], 'model_tokens': {}, 'models': {}, 'tokens': {'cache_read_tokens': 0, 'fresh_input_tokens': 0, 'output_tokens': 0, 'peak_context_tokens': 0, 'thinking_tokens': 0}}
		timeline = [cls.__scan_row(i, r, rows, turn_key, conversation_id, phase, state) for i, r in enumerate(rows)]
		t0, t1 = (cls.__parse_iso(started_at), cls.__parse_iso(completed_at))
		dur_s = round(max(0.0, t1 - t0), 3) if None is not t0 and None is not t1 else None
		# 2026-12-29
		# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
		# https://github.com/dmitry-ai/harness/issues/1290
		q_delta = cls.__compute_quota_delta(quota_start, quota_end)
		usd, unpriced = ModelPricingMatcher.compute_usage_cost(state['model_tokens'], model_pricing or {})
		conc_keys = cls.__compute_overlap(turn_key, started_at, completed_at, existing_metrics)
		# 2026-12-30
		# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
		# https://github.com/dmitry-ai/harness/issues/1307
		cp_count = sum((1 for r in rows if 'CHECKPOINT' == str(r.get('type') or '')))
		prior_fs = any((m.get('turn_key') == turn_key and m.get('phase') == phase and True is m.get('freestyle') for m in existing_metrics))
		metric: dict[str, Any] = {'api_usd_equivalent': usd, 'bash_heredoc_calls': state['bash_heredoc_calls'], 'checkpoint_count': cp_count, 'completed_at': completed_at, 'concurrent_turn_keys': conc_keys, 'concurrent_turns': bool(conc_keys), 'conversation_id': conversation_id, 'duration_s': dur_s, 'freestyle': prior_fs, 'full_file_reads_over_20kb': state['full_file_reads_over_20kb'], 'models': dict(sorted(state['models'].items())), 'phase': phase, 'platform': platform, 'quota_delta': q_delta, 'quota_end': dict(quota_end) if isinstance(quota_end, Mapping) else None, 'quota_start': dict(quota_start) if isinstance(quota_start, Mapping) else None, 'schema_version': cls.SCHEMA_VERSION, 'started_at': started_at, 'step_count': len(rows), 'timeline_file': f'{cls.TIMELINES_SUBDIR}/{cls.__safe_key(turn_key)}.jsonl', 'tokens': state['tokens'], 'turn_key': turn_key, 'unpriced_models': unpriced, 'unpriced_models_detected': bool(unpriced), 'usd_per_quota_pct': cls.__compute_usd_per_pct(usd, q_delta)}
		return (metric, timeline, state['incidents'])
	# @used-by :func:`Df.Harness.lib.completion_commands._capture_begin_quota()`
	@classmethod
	def capture_begin_quota(cls, native: Mapping[str, Any], value: dict[str, Any], *, ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		snap = cls.__query_quota(native, ops or {})
		value['quota_start'] = snap
		return snap
	# @used-by :meth:`TelemetryDigestWriter.__query_quota()`
	@classmethod
	def normalize_quota_snapshot(cls, raw: Mapping[str, Any] | None, *, captured_at: str | None=None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(raw, Mapping):
			buckets: dict[str, dict[str, Any]] = {}
			for b in cls.__iter_quota_buckets(raw):
				bid, frac = (str(b.get('bucketId') or b.get('window') or '').strip(), b.get('remainingFraction'))
				if bid and isinstance(frac, (int, float)) and (not isinstance(frac, bool)):
					buckets[bid] = {'remaining_fraction': float(frac), 'reset_time': b.get('resetTime')}
			if buckets:
				r = {'buckets': dict(sorted(buckets.items())), 'captured_at': captured_at or datetime.now(timezone.utc).isoformat()}
		return r
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__audit_telemetry()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.run()`
	# @used-by :meth:`TelemetryDigestWriter.__record_phase()`
	# @used-by tests/101–120/102.py::T102::t6
	# @used-by tests/121–140/124.py::T124::t8
	# @used-by tests/141–160/155.py::T155::t11
	@classmethod
	def read_metrics(cls, t_dir: Path) -> list[dict[str, Any]]:
		return cls.__read_jsonl_file(Path(t_dir) / cls.METRICS_FILENAME)
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__record_delivered_telemetry()`
	# @used-by :meth:`Df.Harness.Hook.FreestyleCapturer.FreestyleCapturer.__complete_delivered()`
	# @used-by tests/121–140/124.py::T124::t7
	# @used-by tests/141–160/155.py::T155::t7
	# @used-by tests/141–160/156.py::T156::t9
	@classmethod
	def record_delivered(cls, root: Path, native: Mapping[str, Any], turn: Mapping[str, Any], value: Mapping[str, Any], *, ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		return cls.__record_phase(root, native, turn, value, phase='delivered', ops=ops)
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__record_prepared_telemetry()`
	# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__finalize()`
	# @used-by tests/121–140/124.py::T124::t8
	# @used-by tests/121–140/124.py::T124::t9
	@classmethod
	def record_prepared(cls, root: Path, native: Mapping[str, Any], turn: Mapping[str, Any], value: Mapping[str, Any], *, ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		return cls.__record_phase(root, native, turn, value, phase='prepared', ops=ops)
	# @used-by :meth:`Df.Harness.Model.ControlPlaneHealthAuditor.ControlPlaneHealthAuditor.__audit_telemetry()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.run()`
	# @used-by :meth:`TelemetryDigestWriter.__record_phase()`
	# @used-by tests/121–140/124.py::T124::t7
	# @used-by tests/121–140/124.py::T124::t8
	# @used-by tests/121–140/124.py::T124::t9
	# @used-by tests/141–160/149.py::T149::t2
	# @used-by tests/141–160/155.py::T155::t11
	@classmethod
	def telemetry_dir(cls, root: str | Path) -> Path:
		return dfh_project_paths(root, exact_root=True).data_dir / cls.TELEMETRY_SUBDIR
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.run()`
	# @used-by :meth:`TelemetryDigestWriter.__record_phase()`
	# @used-by tests/141–160/149.py::T149::t2
	@classmethod
	def write_bundle(cls, t_dir: Path, metric: Mapping[str, Any], timeline: Sequence[Mapping[str, Any]], incidents: Sequence[Mapping[str, Any]]) -> None:
		base, tl_dir = (Path(t_dir), Path(t_dir) / cls.TIMELINES_SUBDIR)
		tl_dir.mkdir(parents=True, exist_ok=True)
		# 2026-12-30
		# "Implement FreestyleCapturer StopGate auto-publish for freestyle turns":
		# https://github.com/dmitry-ai/harness/issues/1307
		eff_m = {**metric, 'freestyle': True} if (not metric.get('freestyle')) and cls.__is_freestyle_from_turns_dir(base.parent / 'turns', metric) else metric
		with dfh_locked(base / 'telemetry.lock'):
			tl_body = '\n'.join((json.dumps(row, ensure_ascii=False, sort_keys=True) for row in timeline)) + ('\n' if timeline else '')
			dfh_replace_bytes(tl_dir / f"{cls.__safe_key(str(eff_m.get('turn_key') or ''))}.jsonl", tl_body.encode('utf-8'))
			cls.__upsert_jsonl(base / cls.METRICS_FILENAME, [eff_m], lambda row: (str(row.get('turn_key') or ''), str(row.get('phase') or '')))
			if incidents:
				cls.__upsert_jsonl(base / cls.INCIDENTS_FILENAME, incidents, lambda row: (str(row.get('turn_key') or ''), row.get('step_index')))