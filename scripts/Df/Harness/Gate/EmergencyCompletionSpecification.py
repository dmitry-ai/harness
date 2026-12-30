# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
# 2026-12-29
# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
# https://github.com/dmitry-ai/harness/issues/1241
class EmergencyCompletionSpecification:
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`EmergencyCompletionSpecification.matching_record()`
	@staticmethod
	def __has_store_file(turns_dir: Path | str, cid: str) -> bool:
		try:
			r = EmergencyOverrideStore.store_path(turns_dir, cid).is_file()
		except ValueError:
			r = False
		return r
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.__applicable_record()`
	# @used-by :meth:`EmergencyCompletionSpecification.matching_record()`
	@staticmethod
	def is_satisfied_by(rec: Mapping[str, Any] | None, turn_step: int | None) -> bool:
		r = False
		if isinstance(rec, Mapping):
			st = rec.get('status')
			if 'active' == st:
				r = True
			elif 'revoked' == st and int is type(turn_step):
				r = any((int is type(s) and turn_step == s for s in (rec.get('activated_step'), rec.get('revoked_step'), rec.get('revoked_turn_step'))))
		return r
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`Df.Harness.Gate.FreestyleCompletionSpecification.FreestyleCompletionSpecification.is_analytical_state()`
	# @used-by :meth:`EmergencyCompletionSpecification.matching_record_for_steps()`
	# @used-by :meth:`EmergencyCompletionSpecification.overlay_policy()`
	# @used-by tests/101–120/103.py::T103::t12
	# @used-by tests/101–120/103.py::T103::t13
	@classmethod
	def matching_record(cls, turns_dir: Path | str | None, conversation_id: str | None, turn_step: int | None) -> dict[str, Any] | None:
		r, cid = (None, str(conversation_id or '').strip().lower())
		if None is not turns_dir and cid and cls.__has_store_file(turns_dir, cid) and (not EmergencyOverrideStore.is_non_primary_pointer(ActiveTurnPointer.read(turns_dir, cid))):
			rec = EmergencyOverrideStore.load(turns_dir, cid)
			if isinstance(rec, dict) and cls.is_satisfied_by(rec, turn_step):
				r = rec
		return r
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_emergency_mode()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__resolve_handoff_emergency_dir()`
	@classmethod
	def matching_record_for_steps(cls, turns_dir: Path | str | None, conversation_id: str | None, steps: Sequence[int | None]) -> tuple[dict[str, Any] | None, int | None]:
		r: tuple[dict[str, Any] | None, int | None] = (None, None)
		cands = list(dict.fromkeys((s for s in steps if int is type(s)))) or [None]
		for step in cands:
			rec = cls.matching_record(turns_dir, conversation_id, step)
			if None is not rec:
				r = (rec, step)
				break
		return r
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.resolve_answer_policy()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__resolve_policy()`
	# @used-by tests/101–120/103.py::T103::t12
	@classmethod
	def overlay_policy(cls, policy: Any, turns_dir: Path | str | None, conversation_id: str | None, turn_step: int | None) -> Any:
		if isinstance(policy, TurnAspectPolicy) and (not policy.is_emergency()) and None is not cls.matching_record(turns_dir, conversation_id, turn_step):
			r = policy.with_emergency(True)
		else:
			r = policy
		return r
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.__ctx_identity()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.check_runner()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyReportSpecification.EmergencyReportSpecification.check_stop_state()`
	# @used-by :meth:`Df.Harness.Gate.PlanDeliverableSpecification.PlanDeliverableSpecification.resolve_answer_policy()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__resolve_policy()`
	# @used-by :meth:`EmergencyCompletionSpecification.stop_candidate_steps()`
	# @used-by tests/101–120/103.py::T103::t13
	@staticmethod
	def resolve_turn_step(turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> int | None:
		trn = turn if isinstance(turn, Mapping) else {}
		val = turn_state if isinstance(turn_state, Mapping) else {}
		return next((v for v in (trn.get('start_step'), val.get('start_step'), val.get('native_start_step')) if int is type(v)), None)
	# 2026-12-29
	# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
	# https://github.com/dmitry-ai/harness/issues/1241
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_emergency_mode()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__resolve_handoff_emergency_dir()`
	# @used-by tests/101–120/103.py::T103::t13
	@classmethod
	def stop_candidate_steps(cls, last_user_step: int | None, matched_state: Mapping[str, Any] | None, extra_state: Mapping[str, Any] | None=None) -> tuple[int, ...]:
		raw = (last_user_step, cls.resolve_turn_step(None, matched_state), cls.resolve_turn_step(None, extra_state))
		return tuple(dict.fromkeys((s for s in raw if int is type(s))))