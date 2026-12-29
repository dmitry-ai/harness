# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
# 2026-12-28
# "Implement Emergency Mode accountability gate across completion and stop planes":
# https://github.com/dmitry-ai/harness/issues/1166
class EmergencyReportSpecification:
	MARKER = '\U0001d5d8'
	MIN_EXPLANATION_CHARS = 10
	__CAPTURE_CTX: ContextVar[dict[str, Any] | None] = ContextVar('_emergency_capture_ctx', default=None)
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.__evaluate_check()`
	# @used-by :meth:`EmergencyReportSpecification.check_stop_state()`
	# @used-by :meth:`EmergencyReportSpecification.evaluate_text()`
	# @used-by :meth:`EmergencyReportSpecification.has_applicable_record()`
	@staticmethod
	def __applicable_record(turns_dir: Path | str | None, conversation_id: str | None, turn_step: int | None) -> dict[str, Any] | None:
		# 2026-12-29
		# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
		# https://github.com/dmitry-ai/harness/issues/1241
		from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
		rec = EmergencyOverrideStore.load(turns_dir, conversation_id)
		return rec if isinstance(rec, dict) and 'agent_cli' == rec.get('trigger_source') and EmergencyCompletionSpecification.is_satisfied_by(rec, turn_step) else None
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.check_context()`
	@staticmethod
	def __ctx_identity(ctx: Mapping[str, Any]) -> tuple[Path | None, str, int | None]:
		from Df.Harness.lib.completion_core import dfh_turns_folder
		root = ctx.get('root')
		tdir = ctx.get('turns_dir') or (dfh_turns_folder(root) if None is not root else None)
		nat = ctx.get('native') if isinstance(ctx.get('native'), Mapping) else {}
		val = ctx.get('value') if isinstance(ctx.get('value'), Mapping) else {}
		trn = ctx.get('turn') if isinstance(ctx.get('turn'), Mapping) else {}
		cid = str(nat.get('conversation_id') or trn.get('conversation_id') or val.get('conversation_id') or ctx.get('conversation_id') or '').strip()
		# 2026-12-29
		# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
		# https://github.com/dmitry-ai/harness/issues/1241
		from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
		return (tdir, cid, EmergencyCompletionSpecification.resolve_turn_step(trn, val))
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.check_context()`
	# @used-by :meth:`EmergencyReportSpecification.check_runner()`
	@classmethod
	def __evaluate_check(cls, turns_dir: Path | str | None, conversation_id: str | None, text: str, turn_step: int | None) -> dict[str, Any]:
		rec = cls.__applicable_record(turns_dir, conversation_id, turn_step)
		viols = cls.__violations_for_record(rec, text)
		return {'applicable': None is not rec, 'epoch': rec.get('epoch') if None is not rec else None, 'verified': not viols, 'violations': viols}
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.check_context()`
	# @used-by :meth:`EmergencyReportSpecification.check_runner()`
	@staticmethod
	def __raw_text(primary: Any, fallback: Any) -> str:
		return str(primary if None is not primary else (fallback or ''))
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.__stop_violations()`
	@staticmethod
	def __read_prepared_text(state: Mapping[str, Any]) -> str | None:
		prep = state.get('prepared')
		raw = str(prep.get('response_file') or '').strip() if isinstance(prep, Mapping) else ''
		r: str | None = None
		if raw:
			rf = Path(raw)
			if rf.is_file() and (not rf.is_symlink()):
				try:
					r = rf.read_text(encoding='utf-8', errors='replace')
				except OSError:
					r = None
		if None is not r and '<!-- DF-ARTIFACT-BEGIN' in r:
			from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
			r = PlanDeliverableSpecification.split_composite_segments(r)[0]['text']
		return r
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.check_stop_state()`
	@classmethod
	def __stop_violations(cls, state: Mapping[str, Any], rec: Mapping[str, Any]) -> list[str]:
		prep_text = cls.__read_prepared_text(state)
		if None is not prep_text:
			r = cls.__violations_for_record(rec, prep_text)
		else:
			erc = state.get('emergency_report_check') if isinstance(state.get('emergency_report_check'), Mapping) else None
			matched = isinstance(erc, Mapping) and True is erc.get('applicable') and rec.get('epoch') == erc.get('epoch')
			if matched and True is erc.get('verified'):
				r = []
			elif matched and erc.get('violations'):
				r = [str(v) for v in erc['violations']]
			else:
				r = [f'SCOPE-0: agent_cli Emergency Mode requires a response containing {cls.MARKER} and explaining why Emergency Mode was enabled']
		return r
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.__evaluate_check()`
	# @used-by :meth:`EmergencyReportSpecification.__stop_violations()`
	# @used-by :meth:`EmergencyReportSpecification.evaluate_text()`
	@classmethod
	def __violations_for_record(cls, rec: Mapping[str, Any] | None, text: str) -> list[str]:
		viols: list[str] = []
		if None is not rec:
			from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
			if not ' '.join(str(rec.get('reason') or '').strip().split()):
				viols.append('SCOPE-0: agent_cli Emergency Mode record is missing a stored reason')
			body = HeaderRenderer.strip_leading(str(text or '')).strip()
			if cls.MARKER not in body:
				viols.append(f'SCOPE-0: agent_cli Emergency Mode requires explicitly explaining why {cls.MARKER} was activated in your response')
			elif cls.MIN_EXPLANATION_CHARS > len(' '.join(body.replace(cls.MARKER, ' ').split())):
				viols.append(f'SCOPE-0: agent_cli Emergency Mode requires a non-empty explanation (>= {cls.MIN_EXPLANATION_CHARS} chars) alongside {cls.MARKER}')
		return viols
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_evaluate_continuation_reentry()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__capture_unprepared_emergency()`
	# @used-by tests/101–120/116.py::T116::t7
	@classmethod
	@contextmanager
	def capture_scope(cls, emergency_ctx: Mapping[str, Any] | None=None):
		ectx = emergency_ctx if isinstance(emergency_ctx, Mapping) else {}
		tok = cls.__CAPTURE_CTX.set({'emergency_turns_dir': ectx.get('emergency_turns_dir'), 'provenance': ectx.get('completion_provenance')})
		try:
			yield
		finally:
			cls.__CAPTURE_CTX.reset(tok)
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :mod:`Df.Harness.Gate.AnswerChecksGate`
	# @used-by tests/101–120/103.py::T103::t16
	@classmethod
	def check_context(cls, ctx: Mapping[str, Any]) -> list[str]:
		chk = ctx.get('emergency_report_chk')
		if None is chk and (None is not ctx.get('raw_chat_response') or None is not ctx.get('response')):
			tdir, cid, step = cls.__ctx_identity(ctx)
			chk = cls.__evaluate_check(tdir, cid, cls.__raw_text(ctx.get('raw_chat_response'), ctx.get('response')), step)
			if isinstance(ctx, dict):
				ctx['emergency_report_chk'] = chk
			if isinstance(ctx.get('value'), dict):
				ctx['value']['emergency_report_check'] = chk
		return [] if (chk or {}).get('verified', True) else list((chk or {}).get('violations') or ())
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__check_turn_hygiene()`
	# @used-by tests/101–120/103.py::T103::t16
	# @used-by tests/101–120/116.py::T116::t4
	@classmethod
	def check_runner(cls, runner: Any) -> None:
		from Df.Harness.lib.completion_core import dfh_turns_folder
		rpath = getattr(runner, 'path', None)
		tdir = rpath.parent if isinstance(rpath, Path) else dfh_turns_folder(runner.root)
		nat = getattr(runner, 'native', None) if isinstance(getattr(runner, 'native', None), Mapping) else {}
		val = getattr(runner, 'value', None) if isinstance(getattr(runner, 'value', None), Mapping) else {}
		trn = getattr(runner, 'turn', None) if isinstance(getattr(runner, 'turn', None), Mapping) else {}
		cid = str(nat.get('conversation_id') or trn.get('conversation_id') or val.get('conversation_id') or '').strip()
		# 2026-12-29
		# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
		# https://github.com/dmitry-ai/harness/issues/1241
		from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
		chk = cls.__evaluate_check(tdir, cid, cls.__raw_text(getattr(runner, 'raw_chat_response', None), getattr(runner, 'response', '')), EmergencyCompletionSpecification.resolve_turn_step(trn, val))
		runner.value['emergency_report_check'] = chk
		if chk['violations']:
			runner._fail_gate('emergency_report', '; '.join(chk['violations']))
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_emergency_report()`
	@classmethod
	def check_stop_state(cls, state: Mapping[str, Any], *, turns_dir: Path | None=None) -> dict[str, Any] | None:
		from Df.Harness.lib import journal as dfh_journal
		eff_dir = Path(turns_dir) if None is not turns_dir else (dfh_journal.dfh_turns_dir(Path(str(state['project_root']))) if state.get('project_root') else None)
		cid = str(state.get('conversation_id') or '').strip()
		# 2026-12-29
		# "Preserve same-turn Emergency Mode waiver on StopGate after emergency-disable":
		# https://github.com/dmitry-ai/harness/issues/1241
		from Df.Harness.Gate.EmergencyCompletionSpecification import EmergencyCompletionSpecification
		rec = cls.__applicable_record(eff_dir, cid, EmergencyCompletionSpecification.resolve_turn_step(None, state))
		viols = [] if None is rec else cls.__stop_violations(state, rec)
		return None if not viols else {'decision': 'continue', 'reason': f"SCOPE-0 / EMERGENCY-REPORT Stop Gate: {'; '.join(viols)}."}
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_emergency_mode()`
	@classmethod
	def evaluate_stop_text(cls, turns_dir: Path | str | None, conversation_id: str | None, text: str, *, turn_step: int | None=None) -> dict[str, Any] | None:
		viols = cls.evaluate_text(turns_dir, conversation_id, text, turn_step=turn_step)
		return None if not viols else {'decision': 'continue', 'reason': f"SCOPE-0 / EMERGENCY-REPORT Stop Gate: {'; '.join(viols)}."}
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`EmergencyReportSpecification.evaluate_stop_text()`
	# @used-by tests/101–120/103.py::T103::t14
	# @used-by tests/101–120/116.py::T116::t1
	# @used-by tests/101–120/116.py::T116::t2
	@classmethod
	def evaluate_text(cls, turns_dir: Path | str | None, conversation_id: str | None, text: str, *, turn_step: int | None=None) -> list[str]:
		return cls.__violations_for_record(cls.__applicable_record(turns_dir, conversation_id, turn_step), text)
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__resolve_handoff_emergency_dir()`
	@classmethod
	def has_applicable_record(cls, turns_dir: Path | str | None, conversation_id: str | None, turn_step: int | None=None) -> bool:
		return None is not cls.__applicable_record(turns_dir, conversation_id, turn_step)
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :func:`Df.Harness.lib.hook_stop_ops._build_emergency_response()`
	# @used-by :func:`Df.Harness.lib.hook_stop_ops._persist_emergency_state()`
	# @used-by :meth:`EmergencyReportSpecification.resolved_capture_scope()`
	# @used-by tests/101–120/116.py::T116::t7
	@classmethod
	def resolve_capture_provenance(cls, root: Path, native: Mapping[str, Any], *, turns_dir: Path | None=None) -> str:
		scope = cls.__CAPTURE_CTX.get() or {}
		prov = scope.get('provenance')
		if prov in ('emergency_mode', 'stop_gate_emergency_capture'):
			r = str(prov)
		else:
			from Df.Harness.lib import journal as dfh_journal
			cid = str(native.get('conversation_id') or '').strip()
			dirs = [d for d in (scope.get('emergency_turns_dir'), turns_dir, dfh_journal.dfh_turns_dir(root)) if None is not d]
			active = bool(cid) and any((None is not EmergencyOverrideStore.load_active(d, cid) for d in dirs))
			r = 'emergency_mode' if active else 'stop_gate_emergency_capture'
		return r
	# 2026-12-28
	# "Implement Emergency Mode accountability gate across completion and stop planes":
	# https://github.com/dmitry-ai/harness/issues/1166
	# @used-by :func:`Df.Harness.lib.hook_stop_ops.dfh_record_emergency_locked()`
	# @used-by tests/101–120/116.py::T116::t10
	@classmethod
	@contextmanager
	def resolved_capture_scope(cls, root: Path, native: Mapping[str, Any]):
		scope = cls.__CAPTURE_CTX.get() or {}
		prov = cls.resolve_capture_provenance(root, native)
		tok = cls.__CAPTURE_CTX.set({'emergency_turns_dir': scope.get('emergency_turns_dir'), 'provenance': prov})
		try:
			yield prov
		finally:
			cls.__CAPTURE_CTX.reset(tok)