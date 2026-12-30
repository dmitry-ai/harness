# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-30
# "Auto-clear resolved land timeout escalations after successful landing":
# https://github.com/dmitry-ai/harness/issues/1399
from Df.Harness.Git.LandAttemptLedger import ExecutionReceiptRepository, LandAttemptLedger
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.trace import dfh_cmd_from_call, dfh_row_outputs
import re
class LandTimeoutIncidentDetector:
	ESCALATION_STAGE = 'exec1_harness_defect_escalation'
	REPEAT_THRESHOLD = 2
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	__LANDED_TRUE_RE = re.compile(r'"landed"\s*:\s*true\b', re.IGNORECASE)
	__LAND_SUBS = frozenset({'worktree-batch-land', 'worktree-land'})
	__VALID_TRUE_RE = re.compile(r'"valid"\s*:\s*true\b', re.IGNORECASE)
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :meth:`LandTimeoutIncidentDetector.collect_land_success_steps()`
	@classmethod
	def __bg_land_success_steps(cls, rows: list[dict[str, Any]], bg_map: dict[str, str], sub_fn: Any, ext_fn: Any) -> list[int]:
		steps: list[int] = []
		for pos, row in enumerate(rows):
			m_fin = OutcomeParser.BG_TASK_FINISHED_RE.search(str(row.get('content') or '')) if row.get('type') in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'GENERIC') else None
			if None is not m_fin and m_fin.group(1).strip() in bg_map:
				res_txt = m_fin.group(2)
				if 0 == OutcomeParser(res_txt).parse().get('exit_code') and cls.is_land_success_output(sub_fn(bg_map[m_fin.group(1).strip()]), res_txt, ext_fn(res_txt)):
					steps.append(row['step_index'] if isinstance(row.get('step_index'), int) else pos)
		return steps
	# @used-by :meth:`LandTimeoutIncidentDetector.detect()`
	@staticmethod
	def __find_downgrade(rows: list[dict[str, Any]]) -> tuple[int, int] | None:
		seen_timeout_w: int | None = None
		r: tuple[int, int] | None = None
		for row in rows:
			w = row.get('workers')
			is_int = isinstance(w, int) and (not isinstance(w, bool))
			if None is not seen_timeout_w and is_int and w < seen_timeout_w:
				r = (seen_timeout_w, w)
				break
			if (bool(row.get('timed_out')) or bool(row.get('timeout_signature'))) and is_int:
				seen_timeout_w = w if None is seen_timeout_w else max(seen_timeout_w, w)
		return r
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :meth:`LandTimeoutIncidentDetector.collect_land_success_steps()`
	@classmethod
	def __scan_row_land_success(cls, row: dict[str, Any], outs: list[str], step_idx: int, ctx: dict[str, Any]) -> None:
		joined = '\n'.join(outs)
		for idx, call in enumerate((c for c in (row.get('tool_calls') or ()) if isinstance(c, dict))):
			cmd = dfh_cmd_from_call(call)
			if not cmd:
				continue
			out_txt = outs[idx] if idx < len(outs) else joined
			parsed = OutcomeParser(out_txt).parse()
			if parsed.get('background_task_id'):
				ctx['bg_map'][str(parsed['background_task_id'])] = cmd
			elif 0 == parsed.get('exit_code') and cls.is_land_success_output(ctx['sub_fn'](cmd), out_txt, ctx['ext_fn'](out_txt)):
				ctx['steps'].append(step_idx)
	# @used-by :meth:`LandTimeoutIncidentDetector.detect()`
	@staticmethod
	def __tail_after_green(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
		tail: list[dict[str, Any]] = []
		for row in reversed(rows):
			if bool(row.get('valid')):
				break
			tail.append(row)
		tail.reverse()
		return tail
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.classify_command_output()`
	@classmethod
	def classify_land_output(cls, sub: str, obj: dict[str, Any]) -> dict[str, Any] | None:
		stage = str(obj.get('stage') or '').strip()
		if False is obj.get('valid') and cls.ESCALATION_STAGE == stage:
			err = str(obj.get('error') or 'EXEC-1 land timeout escalation').strip()[:90]
			r: dict[str, Any] | None = {'detail': f'{sub} escalated ({stage}): {err}'[:120], 'harness_cli_only': False, 'kind': 'land_timeout_escalation', 'stage': stage}
		else:
			r = None
		return r
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def collect_land_success_steps(cls, rows: list[dict[str, Any]], sub_fn: Any, ext_fn: Any) -> list[int]:
		ctx: dict[str, Any] = {'bg_map': {}, 'ext_fn': ext_fn, 'steps': [], 'sub_fn': sub_fn}
		for pos, row in enumerate(rows):
			if row.get('tool_calls'):
				step_idx = row['step_index'] if isinstance(row.get('step_index'), int) else pos
				cls.__scan_row_land_success(row, dfh_row_outputs(rows, pos), step_idx, ctx)
		return [*ctx['steps'], *cls.__bg_land_success_steps(rows, ctx['bg_map'], sub_fn, ext_fn)]
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.detect_repeated_infra_incidents()`
	# @used-by tests/181–200/182.py::T182::t11
	@classmethod
	def collect_trace_incidents(cls, hits: list[tuple[int, dict[str, Any]]], repeat_threshold: int, *, last_land_success_step: int | None=None, cleared_by_receipt: bool=False) -> list[dict[str, Any]]:
		promo = [(st, h) for st, h in hits if 'land_timeout_escalation' != str(h.get('kind') or '')]
		# 2026-12-30
		# "Auto-clear resolved land timeout escalations after successful landing":
		# https://github.com/dmitry-ai/harness/issues/1399
		esc = [] if cleared_by_receipt else [(st, h) for st, h in hits if 'land_timeout_escalation' == str(h.get('kind') or '') and (None is last_land_success_step or st >= last_land_success_step)]
		out: list[dict[str, Any]] = []
		if repeat_threshold <= len(promo):
			for step_idx, hit in promo:
				stage = str(hit.get('stage') or 'snapshot_promote')
				out.append({'error': hit['detail'], 'hook': stage, 'kind': str(hit.get('kind') or 'snapshot_promote_failure'), 'stage': stage, 'step': step_idx})
		for step_idx, hit in esc:
			stage = str(hit.get('stage') or cls.ESCALATION_STAGE)
			out.append({'error': hit['detail'], 'hook': stage, 'kind': 'land_timeout_escalation', 'stage': stage, 'step': step_idx})
		return out
	# @used-by :meth:`LandTimeoutIncidentDetector.detect_from_context()`
	@classmethod
	def detect(cls, main_repo: Path | str, *, ledger_path: Path | None=None, turn_key: str | None=None, start_ts: float | None=None, end_ts: float | None=None, threshold: int=REPEAT_THRESHOLD) -> list[dict[str, Any]]:
		rows = cls.__tail_after_green(LandAttemptLedger.read_recent(main_repo, ledger_path=ledger_path, turn_key=turn_key, start_ts=start_ts, end_ts=end_ts))
		t_rows = [row for row in rows if bool(row.get('timed_out')) or bool(row.get('timeout_signature'))]
		r: list[dict[str, Any]] = []
		if threshold <= len(t_rows):
			mods = sorted({str(row.get('failed_module') or 'unknown') for row in t_rows})
			r.append({'count': len(t_rows), 'error': f"Repeated land timeouts ({len(t_rows)}x): {', '.join(mods[:4])}", 'failed_modules': mods, 'hook': cls.ESCALATION_STAGE, 'kind': 'land_timeout_escalation', 'stage': cls.ESCALATION_STAGE})
		down = cls.__find_downgrade(rows)
		if None is not down:
			r.append({'error': f'Land worker downgrade after timeout ({down[0]} -> {down[1]})', 'hook': cls.ESCALATION_STAGE, 'kind': 'land_worker_downgrade', 'prev_workers': down[0], 'stage': cls.ESCALATION_STAGE, 'workers': down[1]})
		return r
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def detect_from_context(cls, turn: dict[str, Any] | None, turn_state: dict[str, Any] | None, *, start_ts: float | None=None, end_ts: float | None=None) -> list[dict[str, Any]]:
		ts = turn_state if isinstance(turn_state, dict) else {}
		raw_lp = str(ts.get('land_attempts_path') or '').strip()
		raw_repo = str(ts.get('main_repo') or ts.get('project_root') or '').strip()
		r: list[dict[str, Any]] = []
		if raw_lp or raw_repo:
			lp = Path(raw_lp) if raw_lp else None
			tk = str(ts.get('turn_key') or ts.get('key') or '').strip() or None
			step = turn['start_step'] if isinstance((turn or {}).get('start_step'), int) else 0
			r = [{**it, 'step': step} for it in cls.detect(Path(raw_repo) if raw_repo else Path(raw_lp).parent, ledger_path=lp, turn_key=tk, start_ts=start_ts, end_ts=end_ts)]
		return r
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@staticmethod
	def escalation_steps(hits: list[tuple[int, dict[str, Any]]]) -> set[int]:
		return {st for st, h in hits if 'land_timeout_escalation' == str(h.get('kind') or '')}
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def is_cleared_by_receipt(cls, rows: list[dict[str, Any]], esc_steps: set[int], turn_state: dict[str, Any] | None, bounds: tuple[float | None, float | None]) -> bool:
		ts = turn_state if isinstance(turn_state, dict) else {}
		raw_td, raw_repo = (str(ts.get('turns_dir') or '').strip(), str(ts.get('main_repo') or ts.get('project_root') or '').strip())
		r = False
		if esc_steps and (raw_td or raw_repo):
			kinds = (ExecutionReceiptRepository.WORKTREE_LAND_KIND, ExecutionReceiptRepository.WORKTREE_MERGE_KIND)
			recs = ExecutionReceiptRepository.query(turns_dir=raw_td or None, target_path=raw_repo or None, kinds=kinds, conversation_id=str(ts.get('conversation_id') or '').strip() or None, turn_key=str(ts.get('turn_key') or ts.get('key') or '').strip() or None, start_ts=bounds[0], end_ts=bounds[1])
			rec_ts = max((t for rec in recs if False is not rec.get('valid') and False is not rec.get('landed', True) and None is not (t := ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')))), default=None)
			if None is not rec_ts:
				esc_ts = max((t for pos, row in enumerate(rows) if isinstance(row, dict) and (row['step_index'] if isinstance(row.get('step_index'), int) else pos) in esc_steps for k in ('created_at', 'timestamp', 'ts', 'completed_at') if None is not (t := ExecutionReceiptRepository.parse_iso_ts(row.get(k)))), default=None)
				r = None is esc_ts or rec_ts >= esc_ts
		return r
	# 2026-12-30
	# "Auto-clear resolved land timeout escalations after successful landing":
	# https://github.com/dmitry-ai/harness/issues/1399
	# @used-by :meth:`LandTimeoutIncidentDetector.__bg_land_success_steps()`
	# @used-by :meth:`LandTimeoutIncidentDetector.__scan_row_land_success()`
	@classmethod
	def is_land_success_output(cls, sub: str | None, out_txt: str, objs: list[dict[str, Any]]) -> bool:
		return sub in cls.__LAND_SUBS and (any((True is o.get('valid') and True is o.get('landed') for o in objs)) or bool(cls.__VALID_TRUE_RE.search(out_txt) and cls.__LANDED_TRUE_RE.search(out_txt)))
