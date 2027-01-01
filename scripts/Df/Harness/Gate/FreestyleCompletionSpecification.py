# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
class FreestyleCompletionSpecification:
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by :meth:`FreestyleCompletionSpecification.is_analytical_state()`
	@staticmethod
	def __has_analytical_preset(turn_state: Mapping[str, Any] | None) -> bool:
		ap = turn_state.get('aspect_policy') if isinstance(turn_state, Mapping) else None
		raw = ap.get('presets') if isinstance(ap, Mapping) else ()
		presets = {str(p).strip().lower() for p in raw if isinstance(p, str) and p.strip()} if isinstance(raw, (list, tuple, set, frozenset)) else set()
		return 'analytical' in presets and 'emergency' not in presets and 'freestyle' not in presets
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleCompletionSpecification.matching_record()`
	# @used-by :meth:`FreestyleCompletionSpecification.revoked_step_for()`
	@staticmethod
	def __has_store_file(turns_dir: Path | str, cid: str) -> bool:
		try:
			r = FreestyleOverrideStore.store_path(turns_dir, cid).is_file()
		except ValueError:
			r = False
		return r
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__resolve_provenance()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__is_freestyle_state()`
	# @used-by tests/141–160/145.py::T145::t13
	@classmethod
	def completion_provenance_for(cls, turns_dir: Path | str | None, conversation_id: str | None, turn_step: int | None, turn_state: Mapping[str, Any] | None=None) -> str | None:
		if None is not cls.matching_record(turns_dir, conversation_id, turn_step):
			r: str | None = 'freestyle_mode'
		elif cls.is_analytical_state(turn_state, turns_dir=turns_dir, conversation_id=conversation_id, turn_step=turn_step):
			r = 'analytical_mode'
		else:
			r = None
		return r
	# 2026-12-30
	# "Wire analytical_mode charter and journal provenance into turn lifecycle":
	# https://github.com/dmitry-ai/harness/issues/1342
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_freestyle_mode()`
	# @used-by :meth:`FreestyleCompletionSpecification.completion_provenance_for()`
	@classmethod
	def is_analytical_state(cls, turn_state: Mapping[str, Any] | None, *, turns_dir: Path | str | None=None, conversation_id: str | None=None, turn_step: int | None=None) -> bool:
		r = cls.__has_analytical_preset(turn_state)
		cid = str(conversation_id or (turn_state.get('conversation_id') if isinstance(turn_state, Mapping) else '') or '').strip().lower()
		if r and None is not turns_dir and cid:
			from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
			eff_step = turn_step if int is type(turn_step) else cls.resolve_turn_step(None, turn_state)
			r = (not FreestyleOverrideStore.is_releasing_reviewer(ActiveTurnPointer.read(turns_dir, cid))) and None is EmergencyCompletionSpecification.matching_record(turns_dir, cid, eff_step)
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleCompletionSpecification.matching_record()`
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
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by tests/141–160/145.py::T145::t4
	@classmethod
	def is_step_exempt(cls, turns_dir: Path | str | None, conversation_id: str | None, step: int | None) -> bool:
		if None is not FreestyleOverrideStore.load_active(turns_dir, conversation_id):
			r = True
		else:
			rstep = cls.revoked_step_for(turns_dir, conversation_id)
			r = int is type(rstep) and int is type(step) and step <= rstep
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Platform.Antigravity.IncrementalScanPolicy.IncrementalScanPolicy.__is_unrevoked_freestyle()`
	# @used-by :meth:`FreestyleCompletionSpecification.completion_provenance_for()`
	# @used-by :meth:`FreestyleCompletionSpecification.matching_record_for_steps()`
	# @used-by :meth:`FreestyleCompletionSpecification.overlay_policy()`
	# @used-by tests/141–160/145.py::T145::t4
	@classmethod
	def matching_record(cls, turns_dir: Path | str | None, conversation_id: str | None, turn_step: int | None) -> dict[str, Any] | None:
		r, cid = (None, str(conversation_id or '').strip().lower())
		if None is not turns_dir and cid and cls.__has_store_file(turns_dir, cid) and (not FreestyleOverrideStore.is_releasing_reviewer(ActiveTurnPointer.read(turns_dir, cid))):
			rec = FreestyleOverrideStore.load(turns_dir, cid)
			if isinstance(rec, dict) and cls.is_satisfied_by(rec, turn_step):
				r = rec
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_freestyle_mode()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__resolve_handoff_freestyle_dir()`
	# @used-by tests/141–160/145.py::T145::t12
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
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by tests/141–160/145.py::T145::t4
	@classmethod
	def overlay_policy(cls, policy: Any, turns_dir: Path | str | None, conversation_id: str | None, turn_step: int | None) -> Any:
		if isinstance(policy, TurnAspectPolicy) and (not policy.is_freestyle()) and None is not cls.matching_record(turns_dir, conversation_id, turn_step):
			r = policy.with_freestyle(True)
		else:
			r = policy
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Completion.FreestyleCompletionFastPath.FreestyleCompletionFastPath.__resolve_provenance()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__is_freestyle_state()`
	# @used-by :meth:`FreestyleCompletionSpecification.is_analytical_state()`
	# @used-by :meth:`FreestyleCompletionSpecification.stop_candidate_steps()`
	# @used-by tests/141–160/145.py::T145::t12
	@staticmethod
	def resolve_turn_step(turn: Mapping[str, Any] | None, turn_state: Mapping[str, Any] | None) -> int | None:
		trn = turn if isinstance(turn, Mapping) else {}
		val = turn_state if isinstance(turn_state, Mapping) else {}
		return next((v for v in (trn.get('start_step'), val.get('start_step'), val.get('native_start_step')) if int is type(v)), None)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :func:`Df.Harness.lib.completion_state._freestyle_revoked_step()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.IncrementalScanPolicy.IncrementalScanPolicy.__is_unrevoked_freestyle()`
	# @used-by :meth:`FreestyleCompletionSpecification.is_step_exempt()`
	# @used-by tests/141–160/145.py::T145::t4
	@classmethod
	def revoked_step_for(cls, turns_dir: Path | str | None, conversation_id: str | None) -> int | None:
		r, cid = (None, str(conversation_id or '').strip().lower())
		if None is not turns_dir and cid and cls.__has_store_file(turns_dir, cid):
			rec = FreestyleOverrideStore.load(turns_dir, cid)
			raw = rec.get('revoked_step') if isinstance(rec, Mapping) else None
			if int is type(raw) and 0 <= raw:
				r = raw
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_freestyle_mode()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__resolve_handoff_freestyle_dir()`
	# @used-by tests/141–160/145.py::T145::t12
	@classmethod
	def stop_candidate_steps(cls, last_user_step: int | None, matched_state: Mapping[str, Any] | None, extra_state: Mapping[str, Any] | None=None) -> tuple[int, ...]:
		raw = (last_user_step, cls.resolve_turn_step(None, matched_state), cls.resolve_turn_step(None, extra_state))
		return tuple(dict.fromkeys((s for s in raw if int is type(s))))