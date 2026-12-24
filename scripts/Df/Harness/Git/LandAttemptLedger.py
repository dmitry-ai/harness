# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
from agent_tools.path_registry import project_paths
from agent_tools.storage import locked, replace_bytes
import json
import os
import re
class LandAttemptLedger:
	MAX_ENTRIES = 128
	TIMEOUT_SIGNATURE_RE = re.compile(r'\b(?:Timed\s+out|TimeoutExpired|TimeoutError)\b', re.IGNORECASE)
	__TEST_STAGES = frozenset({'', 'diff_coverage', 'post_land_health', 'tests'})
	# @used-by :meth:`LandAttemptLedger.record()`
	@classmethod
	def __build_entry(cls, *, worktree: Path | str, candidate_tree_sha: str, main_head_sha: str, workers: int | None, res: dict[str, Any], turn_key: str | None) -> dict[str, Any]:
		tr = res.get('test_result') if isinstance(res.get('test_result'), dict) else {}
		stage = str(res.get('stage') or '').strip()
		is_test = stage in cls.__TEST_STAGES
		timed_out = is_test and bool(tr.get('timed_out'))
		fail_txt = f"{tr.get('failure_output') or ''}\n{res.get('error') or ''}" if is_test else ''
		raw_w = workers if isinstance(workers, int) and (not isinstance(workers, bool)) else tr.get('workers')
		eff_w = int(raw_w) if isinstance(raw_w, int) and (not isinstance(raw_w, bool)) else None
		eff_tk = str(turn_key if None is not turn_key else os.environ.get('HARNESS_TURN_KEY') or '').strip()
		return {'candidate_tree_sha': str(candidate_tree_sha or ''), 'failed_module': str(tr.get('failed_module') or '').strip() or None, 'landed': bool(res.get('landed')), 'main_head_sha': str(main_head_sha or ''), 'stage': stage or None, 'timed_out': timed_out, 'timeout_signature': timed_out or (is_test and cls.has_timeout_signature(fail_txt)), 'ts': datetime.now(timezone.utc).isoformat(), 'turn_key': eff_tk, 'valid': bool(res.get('valid')), 'workers': eff_w, 'worktree': Path(worktree).resolve().as_posix()}
	# @used-by :meth:`LandAttemptLedger.read_recent()`
	# @used-by :meth:`LandAttemptLedger.record()`
	@staticmethod
	def __load_lines(path: Path) -> list[dict[str, Any]]:
		rows: list[dict[str, Any]] = []
		if path.is_file():
			try:
				text = path.read_text(encoding='utf-8', errors='replace')
			except OSError:
				text = ''
			for raw in text.splitlines():
				if raw.strip():
					try:
						obj = json.loads(raw)
						if isinstance(obj, dict):
							rows.append(obj)
					except ValueError:
						continue
		return rows
	# @used-by :meth:`LandAttemptLedger.read_recent()`
	@staticmethod
	def __matches_filter(row: dict[str, Any], turn_key: str | None, start_ts: float | None, end_ts: float | None) -> bool:
		r = True
		if turn_key:
			row_tk = str(row.get('turn_key') or '').strip()
			if row_tk:
				r = turn_key == row_tk
			elif None is start_ts:
				r = False
			else:
				r = LandAttemptLedger.__ts_in_window(row.get('ts'), start_ts, end_ts)
		elif None is not start_ts:
			r = LandAttemptLedger.__ts_in_window(row.get('ts'), start_ts, end_ts)
		return r
	# @used-by :meth:`LandAttemptLedger.__matches_filter()`
	@staticmethod
	def __ts_in_window(raw_ts: Any, start_ts: float, end_ts: float | None) -> bool:
		r = False
		if isinstance(raw_ts, str) and raw_ts.strip():
			try:
				val = datetime.fromisoformat(raw_ts.strip().replace('Z', '+00:00')).timestamp()
				r = val >= start_ts and (None is end_ts or val <= end_ts)
			except ValueError:
				r = False
		return r
	# 2026-12-24 "Prevent LandAttemptLedger from writing /ꘖ/data/ into .git/info/exclude": https://github.com/dmitry-ai/harness/issues/896
	# @used-by :meth:`LandAttemptLedger.read_recent()`
	# @used-by :meth:`LandAttemptLedger.record()`
	# @used-by :meth:`test_land_attempt_exclude_guard.LandAttemptExcludeGuardTests.test_01_land_attempt_ledger_uses_isolated_subdir_and_preserves_telemetry_visibility()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
	@staticmethod
	def default_path(main_repo: Path | str) -> Path:
		return project_paths(Path(main_repo).resolve()).data_dir / 'land-attempts' / 'land-attempts.jsonl'
	# @used-by :meth:`LandAttemptLedger.__build_entry()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_01_land_attempt_ledger_ring_buffer_and_timeout_signature_detection()`
	@staticmethod
	def has_timeout_signature(text: str | None) -> bool:
		return bool(LandAttemptLedger.TIMEOUT_SIGNATURE_RE.search(str(text or '')))
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.check_preflight()`
	# @used-by :meth:`Df.Harness.Perf.LandTimeoutIncidentDetector.LandTimeoutIncidentDetector.detect()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_01_land_attempt_ledger_ring_buffer_and_timeout_signature_detection()`
	@classmethod
	def read_recent(cls, main_repo: Path | str, *, ledger_path: Path | None=None, turn_key: str | None=None, start_ts: float | None=None, end_ts: float | None=None, limit: int=64) -> list[dict[str, Any]]:
		path = Path(ledger_path) if None is not ledger_path else cls.default_path(main_repo)
		rows = [row for row in cls.__load_lines(path) if cls.__matches_filter(row, turn_key, start_ts, end_ts)]
		return rows[-max(1, int(limit)):]
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.run_guarded()`
	# @used-by :meth:`test_land_attempt_exclude_guard.LandAttemptExcludeGuardTests.test_01_land_attempt_ledger_uses_isolated_subdir_and_preserves_telemetry_visibility()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_01_land_attempt_ledger_ring_buffer_and_timeout_signature_detection()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_02_escalation_blocks_repeat_unrelated_timeout_and_worker_downgrade_but_allows_related_and_repair()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_03_land_timeout_incident_detector_and_command_incident_classifier_integration()`
	# @used-by :meth:`test_w4_land_timeout_escalation.W4LandTimeoutEscalationTests.test_06_f1_to_f6_production_turn_state_default_workers_index_batch_repair_lease_and_kind()`
	@classmethod
	def record(cls, main_repo: Path | str, *, worktree: Path | str, candidate_tree_sha: str, main_head_sha: str, workers: int | None, res: dict[str, Any], ledger_path: Path | None=None, turn_key: str | None=None, max_entries: int=MAX_ENTRIES) -> dict[str, Any]:
		path = Path(ledger_path) if None is not ledger_path else cls.default_path(main_repo)
		entry = cls.__build_entry(worktree=worktree, candidate_tree_sha=candidate_tree_sha, main_head_sha=main_head_sha, workers=workers, res=res, turn_key=turn_key)
		try:
			WorktreeExcludeManager(path.parent).ensure()
		except (OSError, RuntimeError):
			pass
		path.parent.mkdir(parents=True, exist_ok=True)
		with locked(path.with_suffix('.lock')):
			rows = cls.__load_lines(path)
			rows.append(entry)
			body = ''.join((json.dumps(item, ensure_ascii=False, sort_keys=True) + '\n' for item in rows[-max(1, int(max_entries)):]))
			replace_bytes(path, body.encode('utf-8'))
		return entry
