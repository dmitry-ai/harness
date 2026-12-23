# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Git.LandAttemptLedger import LandAttemptLedger
class LandTimeoutIncidentDetector:
	ESCALATION_STAGE = 'exec1_harness_defect_escalation'
	REPEAT_THRESHOLD = 2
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
	# @used-by :meth:`Df.Harness.Perf.CommandIncidentClassifier.CommandIncidentClassifier.detect_repeated_infra_incidents()`
	@classmethod
	def collect_trace_incidents(cls, hits: list[tuple[int, dict[str, Any]]], repeat_threshold: int) -> list[dict[str, Any]]:
		promo = [(st, h) for st, h in hits if 'land_timeout_escalation' != str(h.get('kind') or '')]
		esc = [(st, h) for st, h in hits if 'land_timeout_escalation' == str(h.get('kind') or '')]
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
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_03_land_timeout_incident_detector_and_command_incident_classifier_integration()`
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
