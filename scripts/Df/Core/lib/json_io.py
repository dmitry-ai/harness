# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
# 2026-11-26 "Extract general duplicated helpers into Df/Core and Df/Qa": https://github.com/dmitry-ai/harness/issues/378
# Serialize value to deterministic UTF-8 JSON bytes ending with a newline.
# @used-by :func:`Df.Harness.lib.admission_ops.dfh_admission_binding()`
# @used-by :func:`Df.Harness.lib.admission_ops.dfh_capture_admission()`
# @used-by :func:`agent_tools.admission._bytes()`
# @used-by :meth:`Df.Harness.Journal.JournalBaselineSpecification.JournalBaselineSpecification.__verify_group_admission()`
def df_json_bytes(value: Any, *, indent: int | str | None=None) -> bytes:
	if None is indent:
		txt = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
	else:
		txt = json.dumps(value, ensure_ascii=False, indent=indent)
	return (txt + '\n').encode('utf-8')
# Read a UTF-8 JSON file and return its top-level dict, or None on missing/invalid/non-dict data.
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_acknowledged_sequence_gaps()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_prune_terminal_conflict_reservations()`
# @used-by :func:`Df.Harness.lib.journal_integrity_ops.dfh_turn_index_for_project()`
# @used-by :func:`agent_tools.project_drift._load_json_dict()`
# @used-by :meth:`Df.Harness.Journal.ForeignSyncQuarantine.ForeignSyncQuarantine.__read_active_marker()`
# @used-by :meth:`Df.Harness.Journal.IdleProbeCache.IdleProbeCache.__read_live()`
# @used-by :meth:`Df.Harness.Journal.IdleProbeCache.IdleProbeCache.record_miss()`
# @used-by :meth:`Df.Harness.Journal.ReservationPreservationPolicy.ReservationPreservationPolicy.__persist_gaps_locked()`
# @used-by :meth:`Df.Harness.Journal.ReservationPreservationPolicy.ReservationPreservationPolicy.reserve_for_state_path()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__abandon_turn()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__handoff_target_live()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__process_turns()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__should_prune_reservation()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__sidecar_is_stale()`
# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.run()`
# @used-by :meth:`Df.Harness.Project.DriftAuditor.DriftAuditor.__title_mismatches()`
# @used-by :meth:`Df.Harness.Project.DriftAuditor.DriftAuditor.audit()`
# @used-by :meth:`Df.Harness.Project.FinalizeDriftGuard.FinalizeDriftGuard.require()`
def df_json_dict_load(path: str | Path) -> dict[str, Any] | None:
	p = Path(path)
	r: dict[str, Any] | None = None
	if p.is_file():
		try:
			parsed = json.loads(p.read_text(encoding='utf-8-sig'))
			if isinstance(parsed, dict):
				r = parsed
		except (OSError, ValueError):
			r = None
	return r