# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
# 2027-01-01
# "Preserve active-wait turn boundaries on retryable preparation failures":
# https://github.com/dmitry-ai/harness/issues/1605
class SegmentDeferralSpecification:
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`SegmentDeferralSpecification.opencode_has_active_wait()`
	@staticmethod
	def __is_child_live_at(child: Mapping[str, Any], msg_ms: int | None, spawned: set[str], start_ms: int | None) -> bool:
		cid, c_cre, c_busy, c_idle = (child.get('id'), child.get('time_created'), child.get('time_busy'), child.get('time_idle'))
		in_turn = (cid in spawned) or (None is not msg_ms and int is type(c_cre) and c_cre <= msg_ms and (None is start_ms or start_ms <= c_cre))
		resumed = int is type(c_busy) and (None is msg_ms or c_busy <= msg_ms) and (None is c_idle or (int is type(c_idle) and c_idle < c_busy))
		return in_turn and (resumed or None is c_idle or (None is not msg_ms and int is type(c_idle) and c_idle > msg_ms))
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`SegmentDeferralSpecification.turn_covers_step()`
	@staticmethod
	def __turn_state_max_step(turn_state: Mapping[str, Any]) -> int:
		steps = [req['native_step'] for req in (turn_state.get('requests') or ()) if isinstance(req, Mapping) and int is type(req.get('native_step'))]
		ap = turn_state.get('aspect_policy') if isinstance(turn_state.get('aspect_policy'), Mapping) else {}
		if int is type(ap.get('compiled_user_step')):
			steps.append(ap['compiled_user_step'])
		return max(steps, default=-1)
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Hook.SubagentChecker.SubagentChecker.__is_unrecorded_deferred()`
	@classmethod
	def allows_open_turn_deferral(cls, is_open_unprepared: bool, turn_state: Mapping[str, Any] | None, next_user_step: Any) -> bool:
		return is_open_unprepared and ((not cls.has_retryable_prepare_failure(turn_state)) or cls.turn_covers_step(turn_state, next_user_step))
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__load_segment_turn_state()`
	# @used-by tests/221–240/230.py::T230::t10
	@staticmethod
	def filter_turn_state_for_start(cand: dict[str, Any] | None, start: int, pending_start: int | None) -> dict[str, Any] | None:
		eff_start = start if None is pending_start else pending_start
		stale = isinstance(cand, dict) and int is type(cand.get('native_start_step')) and cand['native_start_step'] < eff_start
		return None if stale else cand
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`SegmentDeferralSpecification.allows_open_turn_deferral()`
	# @used-by :meth:`SegmentDeferralSpecification.is_retryable_prepare_conflict()`
	@staticmethod
	def has_retryable_prepare_failure(turn_state: Mapping[str, Any] | None) -> bool:
		return isinstance(turn_state, Mapping) and (bool(turn_state.get('admission_failure')) or False is (turn_state.get('readiness_check') or {}).get('verified'))
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.should_defer_unprepared_segment()`
	@staticmethod
	def is_latest_antigravity_turn(native: Mapping[str, Any], turn: Mapping[str, Any]) -> bool:
		cur_s, active_tid = (turn.get('start_step'), native.get('active_turn_id'))
		max_s = max((o['start_step'] for o in (native.get('turns') or ()) if isinstance(o, Mapping) and int is type(o.get('start_step'))), default=-1)
		return (not (active_tid and active_tid != turn.get('turn_id'))) and (not (int is type(cur_s) and cur_s < max_s))
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Completion.JournalReconciler.JournalReconciler.__reconcile_turn()`
	@classmethod
	def is_retryable_prepare_conflict(cls, value: Mapping[str, Any], is_recorded: bool, adopt_conflict: bool) -> bool:
		return (not is_recorded) and cls.has_retryable_prepare_failure(value) and (not adopt_conflict)
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.should_defer_unprepared_segment()`
	# @used-by :meth:`SegmentDeferralSpecification.should_defer_reconcile_turn()`
	@staticmethod
	def next_turn_start_step(native: Mapping[str, Any], turn: Mapping[str, Any]) -> int | None:
		cur_s = turn.get('start_step')
		later = [o['start_step'] for o in (native.get('turns') or ()) if isinstance(o, Mapping) and int is type(o.get('start_step')) and int is type(cur_s) and o['start_step'] > cur_s]
		return min(later) if later else None
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__should_defer_segment()`
	@staticmethod
	def open_turn_window(rows: Sequence[Mapping[str, Any]] | None, segment: Sequence[Mapping[str, Any]], pending_start: int | None, bounds: tuple[int, Any]) -> Sequence[Mapping[str, Any]]:
		start, end = bounds
		if segment and None is not pending_start and pending_start < start and rows:
			r: Sequence[Mapping[str, Any]] = [row for row in rows if isinstance(row, Mapping) and row.get('step_index', -1) > pending_start and (None is end or row.get('step_index', -1) < end)]
		else:
			r = segment
		return r
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`SegmentDeferralSpecification.opencode_is_steered_user()`
	@classmethod
	def opencode_has_active_wait(cls, msg_ts: Any, acc: Mapping[str, Any], db_children: Sequence[Mapping[str, Any]]) -> bool:
		if acc.get('bg_shell_index'):
			r = True
		else:
			msg_ms = msg_ts if int is type(msg_ts) else None
			raw_s = acc.get('start_ms')
			start_ms = raw_s if int is type(raw_s) else None
			spawned = set(acc.get('spawned_child_ids') or ())
			r = any((cls.__is_child_live_at(c, msg_ms, spawned, start_ms) for c in db_children))
		return r
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner.__scan_messages()`
	@classmethod
	def opencode_is_steered_user(cls, cur: Mapping[str, Any] | None, acc: Mapping[str, Any] | None, msg_ts: Any, scope: tuple[bool, Sequence[Mapping[str, Any]]]) -> bool:
		in_reqs, db_children = scope
		if None is cur or None is acc or cur.get('aborted') or in_reqs != bool(cur.get('requests')):
			r = False
		elif cls.opencode_has_active_wait(msg_ts, acc, db_children):
			r = True
		else:
			r = None is cur.get('completion_step') and (not cur.get('response'))
		return r
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`Df.Harness.Journal.ConflictReconcileCompatibility.ConflictReconcileCompatibility.should_defer_unprepared_segment()`
	@classmethod
	def should_defer_reconcile_turn(cls, native: Mapping[str, Any], value: Mapping[str, Any], turn: Mapping[str, Any], *, active_wait: bool=False) -> bool:
		later_s = cls.next_turn_start_step(native, turn)
		return active_wait or (None is not later_s and cls.turn_covers_step(value, later_s))
	# 2027-01-01
	# "Preserve active-wait turn boundaries on retryable preparation failures":
	# https://github.com/dmitry-ai/harness/issues/1605
	# @used-by :meth:`SegmentDeferralSpecification.allows_open_turn_deferral()`
	# @used-by :meth:`SegmentDeferralSpecification.should_defer_reconcile_turn()`
	@classmethod
	def turn_covers_step(cls, turn_state: Mapping[str, Any] | None, step: Any) -> bool:
		return isinstance(turn_state, Mapping) and int is type(step) and step <= cls.__turn_state_max_step(turn_state)