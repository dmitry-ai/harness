# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Add observability for snapshot_promote failures and timeout_fallback/timeout_deny spikes (WT-6)": https://github.com/dmitry-ai/harness/issues/842
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
import math
import os
import re
class CommandIncidentClassifier:
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	__BENIGN_EXIT1_EXES = frozenset({'[', 'cmp', 'diff', 'egrep', 'fgrep', 'findstr', 'grep', 'rg', 'select-string', 'sls', 'test'})
	__CD_PREFIX_EXES = frozenset({'cd', 'chdir', 'pop-location', 'popd', 'push-location', 'pushd', 'set-location', 'sl'})
	__COL0_BRACE_RE = re.compile(r'(?m)^\{')
	__ERR_FIELD_RE = re.compile(r'"error"\s*:\s*"([^"\\\r\n]{1,120})')
	__GIT_DIFF_EXIT1_FLAGS = frozenset({'--exit-code', '--quiet'})
	__INFRA_SUBS = frozenset({'runtime-promote', 'worktree-batch-land', 'worktree-land'})
	__MAX_BG_LOG_BYTES = 524_288
	__PROMO_FALSE_RE = re.compile(r'"promoted"\s*:\s*false\b', re.IGNORECASE)
	__SNAP_INVALID_RE = re.compile(r'(?im)^(?: {1,2}|\t)?"runtime_snapshot"\s*:\s*\{[^{}]{0,400}"valid"\s*:\s*false\b')
	__STAGE_FIELD_RE = re.compile(r'"stage"\s*:\s*"([a-z0-9_]+)"', re.IGNORECASE)
	__TOP_INDENT_KEY_RE = re.compile(r'^(?: {1,2}|\t)"')
	__VALID_FALSE_RE = re.compile(r'"valid"\s*:\s*false\b', re.IGNORECASE)
	SCOPE4_REPEAT_THRESHOLD = 2
	SNAPSHOT_FAILURE_STAGES = frozenset({'ff_merge', 'post_land_health', 'push', 'snapshot_promote', 'worktree_cleanup'})
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# 2026-12-30
	# "Register timeout_analytical_allow decision in hook timing telemetry consumers":
	# https://github.com/dmitry-ai/harness/issues/1361
	TIMEOUT_DECISIONS = frozenset({'timeout_analytical_allow', 'timeout_deny', 'timeout_fallback', 'timeout_self_repair_allow'})
	# @used-by :meth:`CommandIncidentClassifier.__collect_trace_promo_hits()`
	@classmethod
	def __collect_bg_promo_hits(cls, rows: list[dict[str, Any]], bg_map: dict[str, tuple[str, int]], hits: list[tuple[int, dict[str, Any]]]) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		for row in rows:
			m_fin = OutcomeParser.BG_TASK_FINISHED_RE.search(str(row.get('content') or '')) if row.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'GENERIC') else None
			if None is not m_fin and m_fin.group(1).strip() in bg_map:
				cmd, step_idx = bg_map[m_fin.group(1).strip()]
				res_txt = m_fin.group(2)
				hit = cls.classify_command_output(cmd, res_txt, OutcomeParser(res_txt).parse().get('exit_code'))
				if None is not hit:
					hits.append((step_idx, hit))
	# @used-by :meth:`CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def __collect_trace_promo_hits(cls, rows: list[dict[str, Any]]) -> list[tuple[int, dict[str, Any]]]:
		from Df.Harness.lib.trace import dfh_row_outputs
		hits, bg_map = ([], {})
		for pos, row in enumerate(rows):
			calls = [c for c in (row.get('tool_calls') or ()) if isinstance(c, dict)]
			if calls:
				step_idx = row['step_index'] if isinstance(row.get('step_index'), int) else pos
				outs = dfh_row_outputs(rows, pos)
				joined = '\n'.join(outs)
				for idx, call in enumerate(calls):
					cls.__inspect_row_call(call, outs[idx] if idx < len(outs) else joined, step_idx, bg_map, hits)
		cls.__collect_bg_promo_hits(rows, bg_map, hits)
		return hits
	# @used-by :meth:`CommandIncidentClassifier.extract_json_objects()`
	@classmethod
	def __decode_col0_obj(cls, dec: json.JSONDecoder, body: str, idx: int) -> tuple[dict[str, Any] | None, int]:
		try:
			obj, end = dec.raw_decode(body, idx)
			r: tuple[dict[str, Any] | None, int] = (obj if isinstance(obj, dict) else None, end)
		except ValueError:
			r = (cls.__extract_truncated_top_level_obj(body[idx:]), idx + 1)
		return r
	# @used-by :meth:`CommandIncidentClassifier.extract_json_objects()`
	@classmethod
	def __expand_with_bg_log(cls, text: str) -> str:
		raw = text if isinstance(text, str) else ''
		if 'file:///' not in raw.lower():
			r = raw
		else:
			from Df.Harness.Tdd.OutcomeParser import OutcomeParser
			chunks = [raw]
			for uri in OutcomeParser.BG_TASK_LOG_RE.findall(raw)[:2]:
				lp = OutcomeParser.uri_to_local_path(uri)
				if None is not lp and lp.is_file():
					try:
						chunks.append(lp.read_bytes()[:cls.__MAX_BG_LOG_BYTES].decode('utf-8', errors='replace'))
					except OSError:
						pass
			r = '\n'.join(chunks)
		return r
	# @used-by :meth:`CommandIncidentClassifier.__decode_col0_obj()`
	@classmethod
	def __extract_truncated_top_level_obj(cls, snippet: str) -> dict[str, Any] | None:
		lines = (snippet or '').splitlines()
		r: dict[str, Any] | None = None
		if lines:
			first = lines[0]
			nested = first.find('{', 1)
			head = first[:nested] if 0 < nested else first
			top_txt = '\n'.join([head, *(ln for ln in lines[1:] if cls.__TOP_INDENT_KEY_RE.match(ln))])
			r = cls.__parse_truncated_fields(top_txt, snippet)
		return r
	# @used-by :meth:`CommandIncidentClassifier.__resolve_turn_window()`
	@classmethod
	def __first_non_empty(cls, srcs: list[dict[str, Any]], keys: tuple[str, ...]) -> str:
		r = ''
		for src in srcs:
			for k in keys:
				val = str(src.get(k) or '').strip()
				if val:
					r = val
					break
			if r:
				break
		return r
	# @used-by :meth:`CommandIncidentClassifier.__resolve_bounds()`
	@classmethod
	def __first_ts(cls, srcs: list[dict[str, Any]], keys: tuple[str, ...]) -> float | None:
		r: float | None = None
		for src in srcs:
			for k in keys:
				parsed = cls.__parse_ts(src.get(k))
				if None is not parsed:
					r = parsed
					break
			if None is not r:
				break
		return r
	# @used-by :meth:`CommandIncidentClassifier.classify_command_output()`
	# @used-by :meth:`CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def __infra_subcommand(cls, cmd: str) -> str | None:
		from Df.Harness.Command.CommandParser import CommandParser
		r: str | None = None
		for inv in CommandParser.parse_all(str(cmd or '')):
			hit = CommandParser.classify_invocation(inv)
			tgt = Path(str((inv.python_target if inv.is_python and 'script' == inv.python_target_kind else inv.raw_executable) or '').replace('\\', '/')).name.lower()
			if None is not hit and hit[1] in cls.__INFRA_SUBS:
				r = hit[1]
				break
			if 'runtime_snapshot.py' == tgt:
				r = 'runtime-promote'
				break
		return r
	# @used-by :meth:`CommandIncidentClassifier.__collect_trace_promo_hits()`
	@classmethod
	def __inspect_row_call(cls, call: dict[str, Any], out_txt: str, step_idx: int, bg_map: dict[str, tuple[str, int]], hits: list[tuple[int, dict[str, Any]]]) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		from Df.Harness.lib.trace import dfh_cmd_from_call
		cmd = dfh_cmd_from_call(call)
		if cmd:
			parsed = OutcomeParser(out_txt).parse()
			if parsed.get('background_task_id'):
				bg_map[str(parsed['background_task_id'])] = (cmd, step_idx)
			else:
				hit = cls.classify_command_output(cmd, out_txt, parsed.get('exit_code'))
				if None is not hit:
					hits.append((step_idx, hit))
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :meth:`CommandIncidentClassifier.is_benign_search_or_diff_exit1()`
	@classmethod
	def __is_benign_exit1_inv(cls, inv: Any) -> bool:
		r = inv.executable in cls.__BENIGN_EXIT1_EXES
		if (not r) and 'git' == inv.executable:
			from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
			sub_idx = GitWriteCommandInspector.parse_git_argv(inv.args)[0]
			tail = inv.args[sub_idx + 1:] if None is not sub_idx and 'diff' == str(inv.args[sub_idx]).lower() else ()
			r = any((a in cls.__GIT_DIFF_EXIT1_FLAGS for a in (tail[:tail.index('--')] if '--' in tail else tail)))
		return r
	# @used-by :meth:`CommandIncidentClassifier.__match_nested_results()`
	# @used-by :meth:`CommandIncidentClassifier.classify_command_output()`
	@classmethod
	def __match_failure_obj(cls, sub: str, obj: dict[str, Any]) -> dict[str, Any] | None:
		stage = str(obj.get('stage') or '').strip()
		snap = obj.get('runtime_snapshot')
		if False is obj.get('valid') and stage in cls.SNAPSHOT_FAILURE_STAGES:
			err = str(obj.get('error') or stage).strip()[:100]
			r: dict[str, Any] | None = {'detail': f'{sub} failed at stage {stage}: {err}'[:120], 'harness_cli_only': False, 'kind': 'snapshot_promote_failure', 'stage': stage}
		elif isinstance(snap, dict) and False is snap.get('valid'):
			err = str(snap.get('error') or obj.get('error') or 'runtime_snapshot invalid').strip()[:100]
			r = {'detail': f'{sub} runtime_snapshot failed: {err}'[:120], 'harness_cli_only': False, 'kind': 'snapshot_promote_failure', 'stage': 'snapshot_promote'}
		elif 'runtime-promote' == sub and False is obj.get('valid') and False is obj.get('promoted'):
			err = str(obj.get('error') or 'runtime snapshot promotion failed').strip()[:100]
			r = {'detail': f'runtime-promote failed: {err}'[:120], 'harness_cli_only': False, 'kind': 'snapshot_promote_failure', 'stage': 'snapshot_promote'}
		else:
			r = cls.__match_nested_results(sub, obj)
		return r
	# @used-by :meth:`CommandIncidentClassifier.__match_failure_obj()`
	@classmethod
	def __match_nested_results(cls, sub: str, obj: dict[str, Any]) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		items = obj.get('results')
		if False is obj.get('valid') and isinstance(items, list):
			for item in items:
				if isinstance(item, dict):
					hit = cls.__match_failure_obj(sub, item)
					if None is not hit:
						r = hit
						break
		return r
	# @used-by :meth:`CommandIncidentClassifier.__extract_truncated_top_level_obj()`
	@classmethod
	def __parse_truncated_fields(cls, top_txt: str, snippet: str) -> dict[str, Any] | None:
		obj: dict[str, Any] = {}
		if cls.__VALID_FALSE_RE.search(top_txt):
			obj['valid'] = False
		if cls.__PROMO_FALSE_RE.search(top_txt):
			obj['promoted'] = False
		m_st = cls.__STAGE_FIELD_RE.search(top_txt)
		if None is not m_st:
			obj['stage'] = m_st.group(1)
		m_er = cls.__ERR_FIELD_RE.search(top_txt)
		if None is not m_er:
			obj['error'] = m_er.group(1)
		if cls.__SNAP_INVALID_RE.search(snippet):
			obj['runtime_snapshot'] = {'valid': False}
		return obj if False is obj.get('valid') or 'runtime_snapshot' in obj else None
	# @used-by :meth:`CommandIncidentClassifier.__first_ts()`
	# @used-by :meth:`CommandIncidentClassifier.__row_ts_bounds()`
	# @used-by :meth:`CommandIncidentClassifier.__step_ts_bounds()`
	@staticmethod
	def __parse_ts(val: Any) -> float | None:
		if isinstance(val, (int, float)) and (not isinstance(val, bool)) and math.isfinite(val):
			r: float | None = float(val)
		elif isinstance(val, str) and val.strip():
			from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
			r = TimesheetCommon.parse_iso_ts(val)
		else:
			r = None
		return r
	# @used-by :meth:`CommandIncidentClassifier.__resolve_turn_window()`
	@classmethod
	def __resolve_bounds(cls, turn_srcs: list[dict[str, Any]], state_srcs: list[dict[str, Any]], turn: dict[str, Any] | None, rows: list[dict[str, Any]] | None) -> tuple[float | None, float | None]:
		start_ts = cls.__first_ts(turn_srcs, ('request_timestamp', 'started_at', 'start_ts'))
		end_ts = cls.__first_ts(turn_srcs, ('response_timestamp', 'completed_at', 'end_ts'))
		is_done = bool((turn or {}).get('completed'))
		step_min, step_max = cls.__step_ts_bounds((turn or {}).get('step_timestamps'))
		row_min, row_max = cls.__row_ts_bounds(rows) if None is start_ts or (is_done and None is end_ts) else (None, None)
		if None is start_ts:
			start_ts = step_min if None is not step_min else (row_min if None is not row_min else cls.__first_ts([*turn_srcs, *state_srcs], ('created_at',)))
		if None is end_ts:
			end_ts = (step_max if None is not step_max else row_max) if is_done else cls.__first_ts(state_srcs, ('response_timestamp', 'completed_at', 'end_ts'))
		return (start_ts, end_ts)
	# @used-by :meth:`CommandIncidentClassifier.collect_turn_timeout_incidents()`
	# @used-by :meth:`CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def __resolve_turn_window(cls, tc: dict[str, Any], store_dir: str | Path | None, rows: list[dict[str, Any]] | None=None) -> tuple[str, float | None, float | None, str | Path | None]:
		turn = tc.get('turn') if isinstance(tc.get('turn'), dict) else None
		turn_srcs = [s for s in (tc, turn) if isinstance(s, dict)]
		state_srcs = [s for s in (tc.get('turn_state'), tc.get('native')) if isinstance(s, dict)]
		all_srcs = [*turn_srcs, *state_srcs]
		cid = cls.__first_non_empty(all_srcs, ('conversation_id',))
		start_ts, end_ts = cls.__resolve_bounds(turn_srcs, state_srcs, turn, rows)
		raw_store = store_dir if None is not store_dir else (cls.__first_non_empty(all_srcs, ('runtime_store_dir',)) or os.environ.get('HARNESS_RUNTIME_STORE', '').strip() or None)
		return (cid, start_ts, end_ts, raw_store)
	# @used-by :meth:`CommandIncidentClassifier.__resolve_bounds()`
	@classmethod
	def __row_ts_bounds(cls, rows: list[dict[str, Any]] | None) -> tuple[float | None, float | None]:
		stamps: list[float] = []
		for row in (rows or ()):
			if isinstance(row, dict):
				for k in ('created_at', 'timestamp', 'ts', 'completed_at'):
					val = cls.__parse_ts(row.get(k))
					if None is not val:
						stamps.append(val)
		return (min(stamps), max(stamps)) if stamps else (None, None)
	# @used-by :meth:`CommandIncidentClassifier.__resolve_bounds()`
	@classmethod
	def __step_ts_bounds(cls, raw_steps: Any) -> tuple[float | None, float | None]:
		vals = raw_steps.values() if isinstance(raw_steps, dict) else (raw_steps if isinstance(raw_steps, (list, tuple)) else ())
		stamps = [ts for item in vals if None is not (ts := cls.__parse_ts(item))]
		return (min(stamps), max(stamps)) if stamps else (None, None)
	# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
	# @used-by :meth:`CommandIncidentClassifier.__collect_bg_promo_hits()`
	# @used-by :meth:`CommandIncidentClassifier.__inspect_row_call()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__classify_infra_failure()`
	# @used-by tests/181–200/182.py::T182::t10
	@classmethod
	def classify_command_output(cls, cmd: str, out_txt: str, exit_code: int | None) -> dict[str, Any] | None:
		from Df.Harness.Perf.LandTimeoutIncidentDetector import LandTimeoutIncidentDetector
		r: dict[str, Any] | None = None
		sub = cls.__infra_subcommand(cmd) if (not isinstance(exit_code, bool)) and exit_code in (None, 1, 2) else None
		if None is not sub:
			for obj in cls.extract_json_objects(out_txt):
				hit = cls.__match_failure_obj(sub, obj) or LandTimeoutIncidentDetector.classify_land_output(sub, obj)
				if None is not hit:
					r = hit
					break
		return r
	# @used-by :meth:`CommandIncidentClassifier.detect_repeated_infra_incidents()`
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__collect_hook_timeout_incidents()`
	# @used-by tests/81–100/99.py::T99::t14
	@classmethod
	def collect_turn_timeout_incidents(cls, turn_context: dict[str, Any] | None, *, store_dir: str | Path | None=None, rows: list[dict[str, Any]] | None=None) -> list[dict[str, Any]]:
		tc = turn_context if isinstance(turn_context, dict) else {}
		cid, start_ts, end_ts, eff_store = cls.__resolve_turn_window(tc, store_dir, rows=rows) if tc else ('', None, None, None)
		r: list[dict[str, Any]] = []
		if cid and None is not start_ts and (None is end_ts or end_ts >= start_ts):
			from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
			for rec in HookTimingLogRepository(store_dir=eff_store).query(conversation_id=cid, start_ts=start_ts, end_ts=end_ts):
				dec = str(rec.get('decision') or '').strip()
				if dec in cls.TIMEOUT_DECISIONS:
					script, event = (str(rec.get('script') or 'hook'), str(rec.get('event') or 'Hook'))
					elapsed = rec.get('elapsed_ms', 0)
					r.append({'decision': dec, 'detail': f'{dec} on {script} ({event}, {elapsed}ms)'[:120], 'event': event, 'harness_cli_only': False, 'kind': dec, 'script': script, 'ts': str(rec.get('ts') or '')})
		return r
	# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_detect_hook_crashes()`
	# @used-by tests/181–200/182.py::T182::t10
	# @used-by tests/181–200/182.py::T182::t11
	# @used-by tests/81–100/99.py::T99::t14
	@classmethod
	def detect_repeated_infra_incidents(cls, rows: list[dict[str, Any]], turn: dict[str, Any] | None, *, native: dict[str, Any] | None=None, turn_state: dict[str, Any] | None=None, store_dir: str | Path | None=None) -> list[dict[str, Any]]:
		from Df.Harness.Perf.LandTimeoutIncidentDetector import LandTimeoutIncidentDetector
		# 2026-12-30
		# "Auto-clear resolved land timeout escalations after successful landing":
		# https://github.com/dmitry-ai/harness/issues/1399
		hits = cls.__collect_trace_promo_hits(rows)
		tc = {'native': native, 'turn': turn, 'turn_state': turn_state}
		_, start_ts, end_ts, _ = cls.__resolve_turn_window(tc, store_dir, rows=rows)
		esc_steps = LandTimeoutIncidentDetector.escalation_steps(hits)
		last_ok = max(LandTimeoutIncidentDetector.collect_land_success_steps(rows, cls.__infra_subcommand, cls.extract_json_objects), default=None) if esc_steps else None
		cleared = LandTimeoutIncidentDetector.is_cleared_by_receipt(rows, esc_steps, turn_state, (start_ts, end_ts))
		r = LandTimeoutIncidentDetector.collect_trace_incidents(hits, cls.SCOPE4_REPEAT_THRESHOLD, last_land_success_step=last_ok, cleared_by_receipt=cleared)
		deny_hits = [it for it in cls.collect_turn_timeout_incidents(tc, store_dir=store_dir, rows=rows) if 'timeout_deny' == it['kind']]
		if cls.SCOPE4_REPEAT_THRESHOLD <= len(deny_hits):
			start_step = turn['start_step'] if isinstance((turn or {}).get('start_step'), int) else 0
			r.append({'count': len(deny_hits), 'error': f"Repeated timeout_deny ({len(deny_hits)}x): {deny_hits[0]['detail']}", 'hook': 'timeout_deny', 'kind': 'timeout_deny', 'step': start_step})
		r.extend(LandTimeoutIncidentDetector.detect_from_context(turn, turn_state, start_ts=start_ts, end_ts=end_ts))
		return r
	# @used-by :meth:`CommandIncidentClassifier.classify_command_output()`
	# @used-by :meth:`CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def extract_json_objects(cls, text: str) -> list[dict[str, Any]]:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		raw = cls.__expand_with_bg_log(text)
		parts = OutcomeParser.BG_HEADER_SPLIT_RE.split(raw, maxsplit=1)
		body = parts[1] if 2 == len(parts) else raw
		dec, out, pos = (json.JSONDecoder(), [], 0)
		for m in cls.__COL0_BRACE_RE.finditer(body):
			if m.start() >= pos:
				obj, pos = cls.__decode_col0_obj(dec, body, m.start())
				if None is not obj:
					out.append(obj)
		return out
	# 2027-01-01
	# "Exclude benign search exit-1 codes from CommandHygieneAuditSpecification":
	# https://github.com/dmitry-ai/harness/issues/1600
	# @used-by :meth:`Df.Harness.Grounding.CommandHygieneAuditSpecification.CommandHygieneAuditSpecification.__is_real_cmd_failure()`
	# @used-by tests/241–260/242.py::T242::t1
	@classmethod
	def is_benign_search_or_diff_exit1(cls, cmd: str, exit_code: int | None) -> bool:
		r = False
		if (not isinstance(exit_code, bool)) and 1 == exit_code:
			from Df.Harness.Command.CommandParser import CommandParser
			invs = CommandParser.parse_all(str(cmd or ''))
			r = bool(invs) and all((i.executable in cls.__CD_PREFIX_EXES or cls.__is_benign_exit1_inv(i) for i in invs[:-1])) and cls.__is_benign_exit1_inv(invs[-1])
		return r