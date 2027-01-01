# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from types import MappingProxyType
from typing import Any
_FOREIGN_SCAN_HINT: ContextVar[dict[str, Any] | None] = ContextVar('dfh_foreign_scan_hint', default=None)
# 2027-01-01
# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
# https://github.com/dmitry-ai/harness/issues/1617
class IncrementalScanPolicy:
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	FREESTYLE_SCAN_OPTIONS: Mapping[str, Any] = MappingProxyType({'scan_tool_audits': False})
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by :meth:`IncrementalScanPolicy.should_skip_tool_audits()`
	@staticmethod
	def __is_unrevoked_freestyle(turns_dir: Path | None, cid: str) -> bool:
		r = False
		if None is not turns_dir and cid:
			from Df.Harness.lib import completion_state
			spec = completion_state.FreestyleCompletionSpecification
			r = None is spec.revoked_step_for(turns_dir, cid) and None is not spec.matching_record(turns_dir, cid, None)
		return r
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	# @used-by tests/241–260/244.py::T244::t5
	@staticmethod
	@contextmanager
	def foreign_scan_scope(min_start_step: int) -> Iterator[None]:
		hint = {'min_start_step': min_start_step} if int is type(min_start_step) and 0 < min_start_step else None
		tok = _FOREIGN_SCAN_HINT.set(hint)
		try:
			yield
		finally:
			_FOREIGN_SCAN_HINT.reset(tok)
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__init__()`
	# @used-by tests/241–260/244.py::T244::t4
	@staticmethod
	def reconciler_scan_options(from_step: int, existing: Mapping[str, Any] | None=None, *, skip_audits_for_prepared: bool=False) -> dict[str, Any]:
		r = dict(existing) if isinstance(existing, Mapping) else {}
		hint = _FOREIGN_SCAN_HINT.get()
		if isinstance(hint, Mapping):
			for k, v in hint.items():
				r.setdefault(k, v)
		if int is type(from_step) and 0 < from_step:
			r['min_start_step'] = from_step
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		if skip_audits_for_prepared:
			r.setdefault('skip_audits_for_prepared', True)
		return r
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :func:`Df.Harness.lib.journal_sync_ops._sync_foreign_batch()`
	# @used-by tests/241–260/244.py::T244::t1
	@staticmethod
	def resolve_foreign_from_step(turns_dir: Path, ordered: Sequence[tuple[str, Mapping[str, Any]]], cid: str, read_fn: Any) -> int:
		cid_low, steps, missing = (str(cid or '').strip().lower(), [], False)
		for tk, entry in ordered:
			if str(entry.get('conversation_id') or '').strip().lower() != cid_low:
				continue
			try:
				fp = turns_dir / f'{tk}.json'
				st = read_fn(fp) if fp.is_file() else None
			except (OSError, ValueError):
				st = None
			ns = st.get('native_start_step') if isinstance(st, Mapping) else None
			if int is type(ns) and 0 <= ns:
				steps.append(ns)
			else:
				missing = True
				break
		return 0 if missing or (not steps) else min(steps)
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__scan_segment()`
	@staticmethod
	def resolve_min_start_step(scan_options: Mapping[str, Any] | None) -> int:
		raw = scan_options.get('min_start_step') if isinstance(scan_options, Mapping) else 0
		return raw if int is type(raw) and 0 < raw else 0
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__scan_segment()`
	# @used-by tests/241–260/244.py::T244::t1
	@staticmethod
	def should_skip_delivered(min_start_step: int, start: int, end: int | None, ctx: Mapping[str, Any]) -> bool:
		return int is type(min_start_step) and 0 < min_start_step and start < min_start_step and None is not end and None is not ctx.get('journal_entry') and None is ctx.get('pending_start')
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__scan_segment()`
	# @used-by tests/241–260/247.py::T247::t3
	@staticmethod
	def should_skip_tool_audits(scan_options: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None, turns_dir: Path | None, cid: str) -> bool:
		opts = scan_options if isinstance(scan_options, Mapping) else {}
		if False is opts.get('scan_tool_audits'):
			r = True
		elif not bool(opts.get('skip_audits_for_prepared')):
			r = False
		elif isinstance(turn_state, Mapping) and 'prepared' == turn_state.get('status') and isinstance(turn_state.get('exec5_check'), Mapping):
			r = True
		else:
			r = IncrementalScanPolicy.__is_unrevoked_freestyle(turns_dir, cid)
		return r
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__scan_segment()`
	@staticmethod
	def skipped_visited_cids(cid: str, segment: Sequence[Any]) -> set[str]:
		from Df.Harness.Platform.SubagentAnchorResolver import SubagentAnchorResolver
		return {cid, *SubagentAnchorResolver.antigravity_anchors(segment, cid)}
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.run()`
	# @used-by tests/241–260/244.py::T244::t5
	@staticmethod
	def turn_meets_from_step(turn: Mapping[str, Any], from_step: int) -> bool:
		if 0 >= from_step:
			r = True
		else:
			start = turn.get('start_step')
			r = (int is type(start) and start >= from_step) or any((int is type(req.get('native_step')) and req['native_step'] >= from_step for req in (turn.get('requests') or ()) if isinstance(req, Mapping)))
		return r
