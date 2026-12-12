# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Consolidate hook workspace context resolution behind WorkspaceContextFacade": https://github.com/dmitry-ai/harness/issues/598
from __future__ import annotations
from pathlib import Path
from typing import Any
import re
_UUID_RE = re.compile(r'[a-f0-9-]{36}')
class WorkspaceContextFacade:
	# @used-by :meth:`WorkspaceContextFacade.resolve_hook_context()`
	@classmethod
	def __finalize_hook_context(cls, root: Path, session_id: str, t_path: Path | None, *, allow_transcript_fast_paths: bool, backend_override: Path | None, settings_fn: Any) -> dict[str, Any] | None:
		from Df.Harness.lib.hook_stop_ops import dfh_is_child_conversation, dfh_tracked_workspace
		fast_tracked, canon_root = dfh_tracked_workspace(root, projects_dirs=())
		backend, brain_dir, conv_db, conv_dir, projects_dir = cls.__resolve_soft_ag_paths(session_id, t_path, fast_tracked, allow_transcript_fast_paths=allow_transcript_fast_paths, backend_override=backend_override, settings_fn=settings_fn)
		tracked = fast_tracked
		if not fast_tracked and None is not projects_dir:
			tracked, canon_root = dfh_tracked_workspace(root, projects_dirs=(projects_dir,))
		r: dict[str, Any] | None = None
		if tracked and (not dfh_is_child_conversation(backend, session_id, conversations_db=conv_db)):
			r = {'backend': backend, 'brain_dir': brain_dir, 'canon_root': canon_root, 'conversations_db': conv_db, 'conversations_dir': conv_dir, 'session_id': session_id, 't_path': t_path}
		return r
	# @used-by :meth:`WorkspaceContextFacade.resolve_pre_invocation()`
	@staticmethod
	def __resolve_ag_context(root: Path, conversation_id: str, t_path: Path | None, *, backend_override: Path | None, settings_fn: Any) -> tuple[dict | None, dict | None]:
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_terminate_error
		from Df.Harness.lib.hook_stop_ops import dfh_resolve_ag_hook_paths, dfh_tracked_workspace
		fast_tracked, canon_root = dfh_tracked_workspace(root, projects_dirs=())
		err_out, ctx = (None, None)
		try:
			backend, brain_dir, conv_db, conv_dir, projects_dir = dfh_resolve_ag_hook_paths(conversation_id, t_path=t_path, backend_override=backend_override, settings_fn=settings_fn)
		except ValueError as exc:
			err_out = dfh_terminate_error(str(exc)) if fast_tracked and 'exists in multiple Antigravity instances' in str(exc) else {}
		except Exception:
			err_out = {}
		else:
			ctx = {'backend': backend, 'brain_dir': brain_dir, 'canon_root': canon_root, 'conversations_db': conv_db, 'conversations_dir': conv_dir, 'fast_tracked': fast_tracked, 'projects_dir': projects_dir, 't_path': t_path}
		return (err_out, ctx)
	# @used-by :meth:`WorkspaceContextFacade.resolve_pre_invocation()`
	@staticmethod
	def __resolve_pre_invocation_tracked(root: Path, conversation_id: str, ag_ctx: dict[str, Any]) -> dict[str, Any] | None:
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_summary_primary_status
		from Df.Harness.lib.hook_stop_ops import dfh_tracked_workspace
		tracked, canon_root = (True, ag_ctx['canon_root']) if ag_ctx['fast_tracked'] else dfh_tracked_workspace(root, projects_dirs=(ag_ctx['projects_dir'],))
		r: dict[str, Any] | None = None
		if tracked and 'primary' == dfh_summary_primary_status(ag_ctx['conversations_db'], conversation_id):
			r = {**ag_ctx, 'canon_root': canon_root, 'conversation_id': conversation_id}
		return r
	# @used-by :meth:`WorkspaceContextFacade.__finalize_hook_context()`
	@staticmethod
	def __resolve_soft_ag_paths(session_id: str, t_path: Path | None, fast_tracked: bool, *, allow_transcript_fast_paths: bool, backend_override: Path | None, settings_fn: Any) -> tuple[Path, Path, Path, Path, Path | None]:
		use_fast = allow_transcript_fast_paths and fast_tracked and None is backend_override and None is settings_fn and None is not t_path and 5 <= len(t_path.parents) and 'brain' == t_path.parents[3].name
		if use_fast:
			backend, brain_dir = (t_path.parents[4], t_path.parents[3])
			r: tuple[Path, Path, Path, Path, Path | None] = (backend, brain_dir, backend / 'conversation_summaries.db', backend / 'conversations', None)
		else:
			from Df.Harness.lib.hook_stop_ops import dfh_resolve_ag_hook_paths
			r = dfh_resolve_ag_hook_paths(session_id, t_path=t_path, backend_override=backend_override, swallow_errors=True, settings_fn=settings_fn)
		return r
	# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
	# @used-by :meth:`WorkspaceContextFacade.resolve_hook_context()`
	# @used-by :meth:`WorkspaceContextFacade.resolve_pre_invocation()`
	@staticmethod
	def __resolve_opencode_context(payload: dict[str, Any], root: Path, *, backend_override: Path | None, settings_fn: Any) -> dict[str, Any] | None:
		from Df.Harness.lib.hook_opencode_ops import dfh_extract_opencode_session_id, dfh_oc_session_primary_status, dfh_resolve_opencode_hook_db
		from Df.Harness.lib.hook_stop_ops import dfh_tracked_workspace
		cid = dfh_extract_opencode_session_id(payload)
		tracked, canon_root = dfh_tracked_workspace(root, projects_dirs=()) if cid else (False, root)
		r: dict[str, Any] | None = None
		if tracked:
			data_dir, db_p = dfh_resolve_opencode_hook_db(payload, backend_override=backend_override, settings_fn=settings_fn)
			if None is not data_dir and None is not db_p:
				status, canonical_cid = dfh_oc_session_primary_status(db_p, cid)
				if 'primary' == status and canonical_cid:
					r = {'backend': data_dir, 'brain_dir': None, 'canon_root': canon_root, 'conversation_id': canonical_cid, 'conversations_db': db_p, 'conversations_dir': None, 'db_path': db_p, 'fast_tracked': True, 'platform': 'opencode', 'projects_dir': None, 'session_id': canonical_cid, 't_path': None}
		return r
	# @used-by :func:`test_contract_invariants._assert_all_hooks_agree()`
	# @used-by :meth:`Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.__resolve_fallback()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__resolve_tracked_context()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__resolve_tracked_context()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_01_workspace_context_facade_opencode_primary_child_and_untracked()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_01_resolve_pre_invocation_and_hook_context_agree_on_nested_and_file_uri()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
	@classmethod
	def resolve_hook_context(cls, payload: dict[str, Any], *, backend_override: Path | None=None, settings_fn: Any=None, allow_transcript_fast_paths: bool=False, allow_opencode: bool=False) -> dict[str, Any] | None:
		from Df.Harness.lib.hook_opencode_ops import dfh_is_opencode_payload
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_resolve_hook_root
		from Df.Harness.lib.hook_stop_ops import dfh_extract_stop_context
		r: dict[str, Any] | None = None
		if isinstance(payload, dict):
			if dfh_is_opencode_payload(payload):
				root = dfh_resolve_hook_root(payload) if allow_opencode else None
				if None is not root:
					r = cls.__resolve_opencode_context(payload, root, backend_override=backend_override, settings_fn=settings_fn)
			else:
				_, session_id, t_path_raw = dfh_extract_stop_context(payload)
				root = dfh_resolve_hook_root(payload) if session_id else None
				if None is not root:
					t_path = Path(t_path_raw).resolve() if t_path_raw else None
					r = cls.__finalize_hook_context(root, session_id, t_path, allow_transcript_fast_paths=allow_transcript_fast_paths, backend_override=backend_override, settings_fn=settings_fn)
		return r
	# @used-by :func:`test_contract_invariants._assert_all_hooks_agree()`
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__resolve_invocation()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_01_workspace_context_facade_opencode_primary_child_and_untracked()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_01_resolve_pre_invocation_and_hook_context_agree_on_nested_and_file_uri()`
	# @used-by :meth:`test_workspace_context_facade.WorkspaceContextFacadeTests.test_02_multi_instance_terminate_fast_path_and_startup_budget()`
	@classmethod
	def resolve_pre_invocation(cls, payload: dict[str, Any], *, backend_override: Path | None=None, settings_fn: Any=None) -> tuple[dict | None, dict | None]:
		from Df.Harness.lib.hook_opencode_ops import dfh_is_opencode_payload
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_resolve_hook_root
		err_out, ctx = (None, None)
		if isinstance(payload, dict) and dfh_is_opencode_payload(payload):
			root = dfh_resolve_hook_root(payload)
			ctx = cls.__resolve_opencode_context(payload, root, backend_override=backend_override, settings_fn=settings_fn) if None is not root else None
		else:
			cid = str(payload.get('conversationId') or payload.get('sessionId') or '').strip().lower() if isinstance(payload, dict) else ''
			root = dfh_resolve_hook_root(payload) if cid and _UUID_RE.fullmatch(cid) else None
			if None is root:
				err_out = {}
			else:
				t_path_raw = str(payload.get('transcriptPath') or '').strip()
				t_path = Path(t_path_raw).resolve() if t_path_raw else None
				err_out, ag_ctx = cls.__resolve_ag_context(root, cid, t_path, backend_override=backend_override, settings_fn=settings_fn)
				if None is err_out and None is not ag_ctx:
					ctx = cls.__resolve_pre_invocation_tracked(root, cid, ag_ctx)
		return (err_out, ctx)
