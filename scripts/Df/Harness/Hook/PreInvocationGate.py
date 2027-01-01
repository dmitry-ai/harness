# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
from contextlib import nullcontext
from pathlib import Path
# 2026-12-08 "Consolidate hook workspace context resolution behind WorkspaceContextFacade": https://github.com/dmitry-ai/harness/issues/598
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.lib.hook_pre_invocation_ops import dfh_binding_violation_message, dfh_format_turn_begin_message, dfh_latest_completed_user_step, dfh_pre_flush_begin_context, dfh_resolve_opencode_pre_invocation_target, dfh_resolve_pre_invocation_target, dfh_terminate_error
# 2027-01-01
# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
# https://github.com/dmitry-ai/harness/issues/1630
import time
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class PreInvocationGate:
	# @used-by :func:`check_pre_invocation.evaluate_pre_invocation_payload()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_pre_invocation()`
	# @used-by tests/201–220/210.py::T210::t13
	# @used-by tests/201–220/210.py::T210::t15
	# @used-by tests/201–220/210.py::T210::t8
	# @used-by tests/21–40/26.py::T26::t1
	# @used-by tests/241–260/245.py::T245::t3
	def __init__(self, payload: dict, *, backend_override: Path | None=None, settings_fn=None, begin_fn=None) -> None:
		self.__payload = payload
		self.__backend_override = backend_override
		self.__settings_fn = settings_fn
		self.__begin_fn = begin_fn
	# 2026-12-08 "Consolidate hook workspace context resolution behind WorkspaceContextFacade": https://github.com/dmitry-ai/harness/issues/598
	# @used-by :meth:`PreInvocationGate.run()`
	def __resolve_invocation(self) -> tuple[dict | None, dict | None]:
		err_out, ag_ctx = WorkspaceContextFacade.resolve_pre_invocation(self.__payload, backend_override=self.__backend_override, settings_fn=self.__settings_fn)
		ctx = self.__resolve_target(ag_ctx) if None is err_out and None is not ag_ctx else None
		return (err_out, ctx)
	# @used-by :meth:`PreInvocationGate.__resolve_invocation()`
	def __resolve_target(self, ag_ctx: dict) -> dict | None:
		r: dict | None = None
		max_user_step, target_root = self.__resolve_step_and_target(ag_ctx)
		if None is not max_user_step:
			if None is target_root:
				# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
				PreInvocationGate.__sync_handed_off_pointer(ag_ctx, max_user_step)
			else:
				# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
				launcher_root = ag_ctx['canon_root'] if target_root != ag_ctx['canon_root'] else None
				r = {**ag_ctx, 'canon_root': target_root, 'launcher_root': launcher_root, 'max_user_step': max_user_step}
		return r
	# @used-by :meth:`PreInvocationGate.run()`
	def __run_begin(self, ctx: dict, started_mono: float) -> dict:
		from Df.Harness.lib.completion_commands import dfh_begin
		r: dict = {}
		plat = str(ctx.get('platform') or 'antigravity')
		canon_root, backend, conversation_id = (ctx['canon_root'], ctx['backend'], ctx['conversation_id'])
		begin_cb = self.__begin_fn if None is not self.__begin_fn else dfh_begin
		cm = nullcontext() if 'opencode' == plat else dfh_pre_flush_begin_context(ctx['brain_dir'], ctx['conversations_dir'], conversation_id)
		# 2027-01-01
		# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
		# https://github.com/dmitry-ai/harness/issues/1615
		begin_kw = PreInvocationGate.__begin_timeout_kwargs(begin_cb)
		with cm:
			try:
				# 2026-12-31
				# "Cap interactive PreInvocation PolicyCompilerService timeout to 4.0s":
				# https://github.com/dmitry-ai/harness/issues/1541
				res = begin_cb(canon_root, conversation_id, platform=plat, backend=backend, **begin_kw)
			except ValueError as exc:
				violation_msg = dfh_binding_violation_message(exc, canon_root, conversation_id, backend, platform=plat)
				r = dfh_terminate_error(violation_msg) if None is not violation_msg else {}
			except Exception:
				r = {}
			else:
				if 'primary' == res.get('role') and res.get('turn_key') and 'handed_off' != res.get('status'):
					# 2027-01-01
					# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
					# https://github.com/dmitry-ai/harness/issues/1630
					r = PreInvocationGate.__finalize_begin_success(ctx, res, bool(begin_kw.get('defer_foreign_reconcile')), started_mono)
		return r
	# @used-by :func:`check_pre_invocation.evaluate_pre_invocation_payload()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_pre_invocation()`
	# @used-by tests/201–220/210.py::T210::t13
	# @used-by tests/201–220/210.py::T210::t15
	# @used-by tests/201–220/210.py::T210::t8
	# @used-by tests/21–40/26.py::T26::t1
	# @used-by tests/241–260/245.py::T245::t3
	def run(self) -> dict:
		# 2027-01-01
		# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
		# https://github.com/dmitry-ai/harness/issues/1630
		started_mono = time.monotonic()
		err_out, ctx = self.__resolve_invocation()
		if None is not err_out:
			r = err_out
		elif None is ctx:
			r = {}
		else:
			r = self.__run_begin(ctx, started_mono)
		return r
	# 2026-12-31
	# "Cap interactive PreInvocation PolicyCompilerService timeout to 4.0s":
	# https://github.com/dmitry-ai/harness/issues/1541
	# @used-by :meth:`PreInvocationGate.__run_begin()`
	@staticmethod
	def __begin_timeout_kwargs(begin_cb) -> dict[str, object]:
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		import inspect
		r: dict[str, object] = {}
		try:
			params = tuple(inspect.signature(begin_cb).parameters.values())
			has_kw = any((inspect.Parameter.VAR_KEYWORD == p.kind for p in params))
			if has_kw or any(('policy_timeout_s' == p.name for p in params)):
				r['policy_timeout_s'] = PolicyCompilerService.INTERACTIVE_TIMEOUT_S
			# 2027-01-01
			# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
			# https://github.com/dmitry-ai/harness/issues/1615
			if has_kw or any(('defer_foreign_reconcile' == p.name for p in params)):
				r['defer_foreign_reconcile'] = True
		except (TypeError, ValueError):
			r = {}
		return r
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :meth:`PreInvocationGate.__run_begin()`
	@staticmethod
	def __finalize_begin_success(ctx: dict, res: dict, defer_foreign: bool, started_mono: float) -> dict:
		canon_root, conversation_id, plat = (ctx['canon_root'], ctx['conversation_id'], str(ctx.get('platform') or 'antigravity'))
		PreInvocationGate.__write_active_pointer(ctx, res)
		if defer_foreign:
			# 2027-01-01
			# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
			# https://github.com/dmitry-ai/harness/issues/1630
			PreInvocationGate.__reconcile_foreign_best_effort(canon_root, conversation_id, started_mono)
		return PreInvocationGate.__format_begin_response(canon_root, res, conversation_id, plat)
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`PreInvocationGate.__finalize_begin_success()`
	@staticmethod
	def __format_begin_response(canon_root: Path, res: dict, conversation_id: str, plat: str) -> dict:
		from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
		from Df.Harness.lib import journal as dfh_journal
		advs = AdvisoryBus.drain(dfh_journal.dfh_turns_dir(canon_root, explicit_only=True), str(res['turn_key']))
		return dfh_format_turn_begin_message(canon_root, {**res, 'advisories': advs} if advs else res, conversation_id=conversation_id, platform=plat)
	# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`PreInvocationGate.__sync_handed_off_pointer()`
	# @used-by :meth:`PreInvocationGate.__write_active_pointer()`
	# @used-by tests/81–100/81.py::T81::t1
	@staticmethod
	def __pointer_doc(ctx: dict, canon_root: Path, turns_dir: Path, turn_key: str, step: int | None, *, handoff_target: Path | None, launcher_turns: Path | None, turn_id: str | None, policy_digest: dict | None=None) -> dict:
		cid, plat = (ctx['conversation_id'], str(ctx.get('platform') or 'antigravity'))
		s_sig = PreInvocationGate.__state_sig(turns_dir / f'{turn_key}.json')
		prefix = 'oc' if 'opencode' == plat else 'ag'
		eff_tid = turn_id or (f'{prefix}-{cid}-{step}' if None is not step else None)
		extra = {'db_path': str(ctx['db_path'].resolve()), 'platform': 'opencode', 'session_id': cid} if 'opencode' == plat and None is not ctx.get('db_path') else {}
		if isinstance(policy_digest, dict):
			extra['aspect_policy_digest'] = {'policy_state_sig': s_sig, **policy_digest}
		# 2026-12-27 "Persist turn pointer platform for CLI issue scope resolution": https://github.com/dmitry-ai/harness/issues/1056
		return {**extra, 'backend': str(ctx['backend'].resolve()), 'canon_root': str(canon_root.resolve()), 'conversation_id': cid, 'handoff_target_root': str(handoff_target.resolve()) if None is not handoff_target else None, 'launcher_turns_dir': str(launcher_turns.resolve()) if None is not launcher_turns else None, 'native_start_step': step, 'platform': plat, 'role': 'primary', 'schema_version': 1, 'state_sig': s_sig, 't_path': str(ctx['t_path'].resolve()) if None is not ctx.get('t_path') else None, 'turn_id': eff_tid, 'turn_key': turn_key, 'turns_dir': str(turns_dir.resolve())}
	# 2027-01-01
	# "Isolate current-turn PreInvocation initialization before foreign reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1615
	# @used-by :meth:`PreInvocationGate.__finalize_begin_success()`
	@staticmethod
	def __reconcile_foreign_best_effort(canon_root: Path, conversation_id: str, started_mono: float) -> None:
		try:
			# 2027-01-01
			# "Quarantine crash-prone foreign turns via ForeignSyncQuarantine":
			# https://github.com/dmitry-ai/harness/issues/1630
			from Df.Harness.Journal.ForeignSyncQuarantine import ForeignSyncQuarantine
			from Df.Harness.lib.completion_commands import dfh_sync
			from Df.Harness.lib.completion_core import dfh_journal_dir, dfh_read_meta, dfh_turns_folder
			from Df.Harness.lib.journal_sync_ops import dfh_reconcile_foreign_open_reservations
			with ForeignSyncQuarantine.interactive_budget_scope(ForeignSyncQuarantine.resolve_interactive_deadline(started_mono)):
				dfh_reconcile_foreign_open_reservations(canon_root, conversation_id, folder_fn=dfh_turns_folder, dir_fn=dfh_journal_dir, read_fn=dfh_read_meta, sync_fn=dfh_sync)
		except Exception:
			pass
	# @used-by :meth:`PreInvocationGate.__resolve_target()`
	@staticmethod
	def __resolve_step_and_target(ag_ctx: dict) -> tuple[int | None, Path | None]:
		if 'opencode' == ag_ctx.get('platform'):
			from Df.Harness.lib.hook_opencode_ops import dfh_oc_latest_user_turn
			max_user_step, user_text = dfh_oc_latest_user_turn(ag_ctx.get('db_path'), ag_ctx['conversation_id'])
			target_root = dfh_resolve_opencode_pre_invocation_target(ag_ctx['canon_root'], ag_ctx['backend'], ag_ctx['conversation_id'], max_user_step, user_text) if None is not max_user_step else None
		else:
			max_user_step = dfh_latest_completed_user_step(ag_ctx['conversations_dir'], ag_ctx['conversation_id'])
			target_root = dfh_resolve_pre_invocation_target(ag_ctx['canon_root'], ag_ctx['backend'], ag_ctx['conversation_id'], max_user_step, ag_ctx['brain_dir'], ag_ctx['conversations_dir'], ag_ctx['t_path']) if None is not max_user_step else None
		return (max_user_step, target_root)
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`PreInvocationGate.__pointer_doc()`
	@staticmethod
	def __state_sig(path: Path) -> list[int] | None:
		try:
			st = path.stat()
			r: list[int] | None = [st.st_mtime_ns, st.st_size]
		except OSError:
			r = None
		return r
	# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
	# @used-by :meth:`PreInvocationGate.__resolve_target()`
	@staticmethod
	def __sync_handed_off_pointer(ag_ctx: dict, step: int) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.lib import journal as dfh_journal
		from Df.Harness.lib.turn_routing_ops import dfh_resolve_active_turn_state
		orig_turns, cid = (dfh_journal.dfh_turns_dir(ag_ctx['canon_root'], explicit_only=True), ag_ctx['conversation_id'])
		orig_st = dfh_resolve_active_turn_state(orig_turns, cid, step) if orig_turns.is_dir() else None
		h_info = orig_st.get('handed_off_to') if isinstance(orig_st, dict) and 'handed_off' == orig_st.get('status') and isinstance(orig_st.get('handed_off_to'), dict) else {}
		h_raw = str(h_info.get('project_root') or '').strip()
		if h_raw and Path(h_raw).is_dir():
			t_root = Path(h_raw).resolve()
			t_turns = dfh_journal.dfh_turns_dir(t_root, explicit_only=True)
			t_st = dfh_resolve_active_turn_state(t_turns, cid, step) if t_turns.is_dir() else None
			eff_tk = str((t_st or orig_st).get('key') or '').strip()
			# 2026-12-13 "Clear ActiveTurnPointer on abandoned transitions and fix OpenCode adapter doc path": https://github.com/dmitry-ai/harness/issues/699
			if eff_tk and (t_st or {}).get('status') not in ('abandoned', 'delivered'):
				doc = PreInvocationGate.__pointer_doc(ag_ctx, t_root, t_turns if isinstance(t_st, dict) else orig_turns, eff_tk, step, handoff_target=t_root, launcher_turns=orig_turns, turn_id=str((t_st or orig_st).get('native_turn_id') or '').strip() or None)
				ActiveTurnPointer.write(orig_turns, cid, doc)
				if isinstance(t_st, dict) and t_turns.is_dir() and t_turns.resolve() != orig_turns.resolve():
					ActiveTurnPointer.write(t_turns, cid, doc)
	# 2026-12-08 "Implement stdlib ActiveTurnPointer and hook sidecar lifecycle": https://github.com/dmitry-ai/harness/issues/631
	# @used-by :meth:`PreInvocationGate.__finalize_begin_success()`
	@staticmethod
	def __write_active_pointer(ctx: dict, res: dict) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.lib import journal as dfh_journal
		canon_root, cid = (ctx['canon_root'], ctx['conversation_id'])
		turns_dir = dfh_journal.dfh_turns_dir(canon_root, explicit_only=True)
		l_root = ctx.get('launcher_root')
		l_turns = dfh_journal.dfh_turns_dir(l_root, explicit_only=True) if None is not l_root else None
		# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
		doc = PreInvocationGate.__pointer_doc(ctx, canon_root, turns_dir, str(res['turn_key']), ctx.get('max_user_step'), handoff_target=canon_root if None is not l_turns else None, launcher_turns=l_turns, turn_id=None, policy_digest=res.get('aspect_policy_digest'))
		if turns_dir.is_dir():
			ActiveTurnPointer.write(turns_dir, cid, doc)
		if None is not l_turns and l_turns.is_dir() and l_turns.resolve() != turns_dir.resolve():
			ActiveTurnPointer.write(l_turns, cid, doc)