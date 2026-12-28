# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Iterable, Mapping
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import sqlite3
# 2026-12-28
# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
# https://github.com/dmitry-ai/harness/issues/1173
class WarmContinuationEvaluator:
	MAX_WARM_ROUNDS = 2
	OPEN = 'OPEN'
	WARM_CACHE_TTL_SECONDS = 600
	WARM_REWRITE_RATIO_LIMIT = 0.5
	__COMPACT_TYPES = frozenset({'checkpoint', 'compacted', 'context_compacted'})
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`WarmContinuationEvaluator.apply_warm_state()`
	@staticmethod
	def __resolve_warm_reviewer(index: Mapping[str, Any], review_id: str, reviewer_id: str | None, reviewer_final_step: int | None) -> tuple[str | None, int | None, bool]:
		matched = next((it for it in reversed(index.get('reviews') or ()) if isinstance(it, Mapping) and it.get('review_id') == review_id), None)
		eff_rev = str(reviewer_id or (matched.get('reviewer_id') if None is not matched else '') or (review_id.split(':', 1)[0] if ':' in review_id else '')).strip() or None
		raw_step = reviewer_final_step if None is not reviewer_final_step else (matched.get('reviewer_final_step') if None is not matched else None)
		compacted = bool(matched.get('reviewer_compacted')) if None is not matched else False
		return (eff_rev, raw_step if isinstance(raw_step, int) and (not isinstance(raw_step, bool)) else None, compacted)
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`WarmContinuationEvaluator.detect_proof_compaction()`
	@staticmethod
	def __sqlite_compacted(log_p: Path, reviewer_id: Any, final_step: Any) -> bool:
		sid = str(reviewer_id or '').strip()
		has_step = isinstance(final_step, int) and (not isinstance(final_step, bool))
		r = False
		if sid:
			try:
				with closing(sqlite3.connect(log_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					sql = "SELECT 1 FROM session_message WHERE LOWER(session_id)=LOWER(?) AND type='compaction'" + (' AND seq<=? LIMIT 1' if has_step else ' LIMIT 1')
					r = None is not conn.execute(sql, (sid, final_step) if has_step else (sid,)).fetchone()
			except (OSError, sqlite3.Error):
				r = False
		return r
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`WarmContinuationEvaluator.evaluate()`
	@classmethod
	def __warm_reset_reason(cls, entry: Mapping[str, Any], module_hashes: Mapping[str, str] | None, now_iso: str | None, reviewer_compacted: bool) -> str | None:
		checks = ((cls.OPEN == entry.get('state'), 'artifact_open'), (reviewer_compacted or bool(entry.get('reviewer_compacted')), 'reviewer_compacted'), (cls.MAX_WARM_ROUNDS <= int(entry.get('warm_rounds_used') or 0), 'max_warm_rounds_reached'), (not str(entry.get('active_reviewer_id') or '').strip(), 'no_active_reviewer'), (cls.__warm_ttl_expired(entry.get('last_verdict_at'), now_iso), 'cache_ttl_expired'), (None is not module_hashes and cls.WARM_REWRITE_RATIO_LIMIT < cls.__warm_rewrite_ratio(entry.get('last_module_hashes') or {}, module_hashes), 'module_rewrite_exceeded'))
		return next((msg for cond, msg in checks if cond), None)
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`WarmContinuationEvaluator.__warm_reset_reason()`
	@staticmethod
	def __warm_rewrite_ratio(prev_h: Mapping[str, str], cur_h: Mapping[str, str]) -> float:
		union = set(prev_h) | set(cur_h)
		return sum((1 for k in union if prev_h.get(k) != cur_h.get(k))) / max(4, len(union)) if union else 0.0
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`WarmContinuationEvaluator.__warm_reset_reason()`
	@classmethod
	def __warm_ttl_expired(cls, last_verdict_at: Any, now_iso: str | None) -> bool:
		r = True
		if isinstance(last_verdict_at, str) and last_verdict_at.strip():
			try:
				prev_dt = datetime.fromisoformat(last_verdict_at.strip().replace('Z', '+00:00'))
				now_dt = datetime.fromisoformat(now_iso.strip().replace('Z', '+00:00')) if isinstance(now_iso, str) and now_iso.strip() else datetime.now(timezone.utc)
				r = cls.WARM_CACHE_TTL_SECONDS < (now_dt - prev_dt).total_seconds()
			except ValueError:
				r = True
		return r
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.record_verdict()`
	# @used-by tests/81–100/84.py::T84::t3
	@classmethod
	def apply_warm_state(cls, entry: dict[str, Any], index: Mapping[str, Any], review_id: str, meta: str | Mapping[str, Any]) -> None:
		m = meta if isinstance(meta, Mapping) else {'now_iso': str(meta)}
		now_iso = str(m.get('now_iso') or '')
		eff_rev, eff_step, compacted = cls.__resolve_warm_reviewer(index, review_id, m.get('reviewer_id'), m.get('reviewer_final_step'))
		if eff_rev:
			prev_rev, eff_low = (str(entry.get('active_reviewer_id') or '').strip().lower(), eff_rev.lower())
			prior_seen = prev_rev != eff_low and any((isinstance(r, Mapping) and str(r.get('reviewer_id') or '').strip().lower() == eff_low and r.get('review_id') != review_id for r in (*(index.get('reviews') or ()), *(index.get('aborted_dispatches') or ()))))
			used = cls.MAX_WARM_ROUNDS if prior_seen else (int(entry.get('warm_rounds_used') or 0) + 1 if prev_rev == eff_low else 0)
			next_active = None if compacted or cls.MAX_WARM_ROUNDS <= used else eff_rev
			entry.update({'active_reviewer_id': next_active, 'warm_rounds_used': used, 'last_reviewer_final_step': eff_step, 'last_verdict_at': now_iso, 'reviewer_compacted': compacted})
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.clear_active_reviewer()`
	@staticmethod
	def clear_active_reviewer(index: dict[str, Any], *, reviewer_id: str | None=None, artifact_key: str | None=None) -> bool:
		mutated, rev_low = (False, str(reviewer_id or '').strip().lower())
		for key, entry in (index.get('convergence_ledgers') or {}).items():
			if isinstance(entry, dict) and (None is artifact_key or key == artifact_key):
				cur_rev = str(entry.get('active_reviewer_id') or '').strip().lower()
				if cur_rev and ((not rev_low) or cur_rev == rev_low):
					entry.update({'active_reviewer_id': None, 'last_reviewer_final_step': None})
					mutated = True
		return mutated
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.detect_proof_compaction()`
	# @used-by tests/81–100/84.py::T84::t4
	@classmethod
	def detect_proof_compaction(cls, proof: Mapping[str, Any], *, iter_rows: Callable[[Path], Iterable[dict[str, Any]]] | None=None) -> bool:
		r = bool(proof.get('compacted')) or 0 < int(proof.get('compaction_count') or 0)
		raw_log = proof.get('native_log')
		if (not r) and isinstance(raw_log, (str, Path)) and str(raw_log).strip() and (log_p := Path(raw_log)).is_file():
			suf = log_p.suffix.lower()
			if 'opencode-ui' == proof.get('surface') or suf in ('.db', '.sqlite', '.sqlite3'):
				r = cls.__sqlite_compacted(log_p, proof.get('reviewer_id'), proof.get('final_step'))
			elif '.jsonl' == suf and None is not iter_rows:
				r = cls.is_jsonl_compacted(log_p, iter_rows=iter_rows)
		return r
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.evaluate_warm_continuation()`
	@classmethod
	def evaluate(cls, entry: Any, *, module_hashes: Mapping[str, str] | None=None, now_iso: str | None=None, reviewer_compacted: bool=False) -> dict[str, Any]:
		if not isinstance(entry, Mapping):
			r: dict[str, Any] = {'eligible': False, 'active_reviewer_id': None, 'warm_rounds_used': 0, 'max_warm_rounds': cls.MAX_WARM_ROUNDS, 'last_reviewer_final_step': None, 'reset_reason': 'no_active_reviewer'}
		else:
			reason = cls.__warm_reset_reason(entry, module_hashes, now_iso, reviewer_compacted)
			active = str(entry.get('active_reviewer_id') or '').strip() or None
			r = {'eligible': None is reason, 'active_reviewer_id': active if None is reason else None, 'warm_rounds_used': int(entry.get('warm_rounds_used') or 0), 'max_warm_rounds': cls.MAX_WARM_ROUNDS, 'last_reviewer_final_step': entry.get('last_reviewer_final_step') if None is reason else None, 'reset_reason': reason}
		return r
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__jsonl_compacted()`
	# @used-by :meth:`WarmContinuationEvaluator.detect_proof_compaction()`
	@classmethod
	def is_jsonl_compacted(cls, log_p: Path, *, iter_rows: Callable[[Path], Iterable[dict[str, Any]]]) -> bool:
		r = False
		for row in iter_rows(log_p):
			rt = str(row.get('type') or '').lower()
			pt = str(row['payload'].get('type') or '').lower() if isinstance(row.get('payload'), dict) else ''
			if rt in cls.__COMPACT_TYPES or (rt in ('event_msg', 'response_item') and pt in cls.__COMPACT_TYPES):
				r = True
				break
		return r
	# 2026-12-28
	# "Extract WarmContinuationEvaluator from ConvergenceLedger for CODE-4 headroom":
	# https://github.com/dmitry-ai/harness/issues/1173
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.round_start_step_for_reviewer()`
	@staticmethod
	def round_start_step_for_reviewer(entry: Any, reviewer_id: str) -> int | None:
		active = str(entry.get('active_reviewer_id') or '').strip().lower() if isinstance(entry, Mapping) else ''
		step = entry.get('last_reviewer_final_step') if isinstance(entry, Mapping) else None
		return step if active and active == str(reviewer_id or '').strip().lower() and isinstance(step, int) and (not isinstance(step, bool)) else None
