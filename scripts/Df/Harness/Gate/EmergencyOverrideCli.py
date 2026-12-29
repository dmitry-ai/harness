# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.lib.completion_core import dfh_env_conversation_id, dfh_turns_folder
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.runtime_context import dfh_platform_name
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
import json
import sqlite3
# 2026-12-28
# "Implement Emergency Mode CLI commands and lazy registry wiring":
# https://github.com/dmitry-ai/harness/issues/1154
# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_cli_group()`
class EmergencyOverrideCli:
	__MIN_REASON_LEN = 10
	__NON_PRIMARY_ROLES = frozenset({'arch', 'arch-auditor', 'arch-strategist', 'child', 'strategist'})
	__RESOLVE_ERRORS = (OSError, RuntimeError, ValueError, sqlite3.Error)
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.register_commands()`
	def register(self, register_fn: Callable) -> None:
		common = (('project', {'type': Path}), ('--conversation', {'help': 'Actual current native conversation UUID; Codex can use CODEX_THREAD_ID'}), ('--backend', {'type': Path, 'help': 'Optional explicit native backend directory override'}))
		exit_fn = lambda res: 0 if res.get('valid') else 2
		register_fn('emergency-disable', 'Revoke active Emergency Mode for the current primary conversation', (*common, ('--reason', {'default': '', 'help': 'Optional audit reason for revoking Emergency Mode'})), EmergencyOverrideCli.exec_disable, exit_code_fn=exit_fn)
		register_fn('emergency-enable', 'Activate Emergency Mode for the current primary conversation', (*common, ('--reason', {'required': True, 'help': 'Explicit explanation (>= 10 chars) of the production emergency or incident'})), EmergencyOverrideCli.exec_enable, exit_code_fn=exit_fn)
		register_fn('emergency-status', 'Inspect Emergency Mode status for the current primary conversation', common, EmergencyOverrideCli.exec_status, exit_code_fn=exit_fn)
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.__is_non_primary()`
	@staticmethod
	def __has_configured_parent(cid: str, adapter: str, be_raw: str) -> bool:
		if be_raw:
			r = bool(HookWorkspaceLocator.summary_parent_cid(Path(be_raw), cid))
		else:
			parent = TurnScopeResolver.resolve_primary_cid(adapter, cid)
			r = bool(parent) and parent.lower() != cid.lower()
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.__resolve_context()`
	@classmethod
	def __is_non_primary(cls, root_p: Path, cid: str, adapter: str, args) -> bool:
		ptr = ActiveTurnPointer.read(dfh_turns_folder(root_p), cid)
		if isinstance(ptr, Mapping) and (str(ptr.get('role') or '').strip().lower() in cls.__NON_PRIMARY_ROLES or str(ptr.get('agent') or '').strip().lower() in cls.__NON_PRIMARY_ROLES):
			r = True
		else:
			t_raw = str((ptr or {}).get('t_path') or '').strip()
			be_raw = str(getattr(args, 'backend', None) or (ptr or {}).get('backend') or '').strip()
			db_raw = cls.__resolve_oc_db(cid, adapter, ptr, be_raw)
			payload = {'backend': be_raw, 'conversationId': cid, 'cwd': str(root_p), 'dbPath': db_raw, 'transcriptPath': t_raw}
			r = EmergencyOverrideStore.is_child_or_reviewer_payload(payload) or cls.__has_configured_parent(cid, adapter, be_raw)
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.__resolve_context()`
	@staticmethod
	def __latest_step_from_pointer(turns_dir: Path, cid: str) -> int | None:
		ptr = ActiveTurnPointer.read(turns_dir, cid)
		r: int | None = None
		if isinstance(ptr, Mapping):
			raw_td = str(ptr.get('turns_dir') or '').strip()
			st_dir = Path(raw_td) if raw_td and Path(raw_td).is_dir() else turns_dir
			tk = str(ptr.get('turn_key') or '').strip()
			st = EmergencyOverrideCli.__read_state_json(st_dir / f'{tk}.json') if tk else None
			st_step = st.get('native_start_step') if isinstance(st, Mapping) else None
			ptr_step = ptr.get('native_start_step')
			r = st_step if int is type(st_step) else (ptr_step if int is type(ptr_step) else None)
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.__latest_step_from_pointer()`
	@staticmethod
	def __read_state_json(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file() and (not path.is_symlink()):
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
				r = data if isinstance(data, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.__resolve_context()`
	@staticmethod
	def __resolve_cid_and_adapter(args) -> tuple[str, str]:
		eff_plat = dfh_platform_name(getattr(args, 'platform', None))
		adapter = dfh_platform_adapter_name(eff_plat)
		cid = str(getattr(args, 'conversation', None) or dfh_env_conversation_id(adapter) or '').strip()
		if not cid:
			raise ValueError('Select the active primary conversation via --conversation <uuid-or-session-id> or platform env var')
		return (cid, 'opencode' if cid.startswith('ses_') else adapter)
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.exec_disable()`
	# @used-by :meth:`EmergencyOverrideCli.exec_enable()`
	# @used-by :meth:`EmergencyOverrideCli.exec_status()`
	@staticmethod
	def __resolve_context(args) -> tuple[Path, Path, str, int | None]:
		unwrapped = HookWorkspaceLocator.unwrap_project_root(Path(args.project).resolve())
		root_p = dfh_canonicalize_root_dir(unwrapped, dfh_load_registry())
		turns_dir = dfh_turns_folder(root_p)
		cid, adapter = EmergencyOverrideCli.__resolve_cid_and_adapter(args)
		if EmergencyOverrideCli.__is_non_primary(root_p, cid, adapter, args):
			raise ValueError('Emergency Mode CLI is restricted to primary conversations')
		return (root_p, turns_dir, cid, EmergencyOverrideCli.__latest_step_from_pointer(turns_dir, cid))
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.__is_non_primary()`
	@staticmethod
	def __resolve_oc_db(cid: str, adapter: str, ptr: Mapping[str, Any] | None, be_raw: str) -> str:
		db_raw = str((ptr or {}).get('db_path') or '').strip()
		if (not db_raw) and 'opencode' == adapter and (not be_raw):
			from Df.Harness.lib.oc_db import dfh_oc_resolve_session_db
			db_p, _, _ = dfh_oc_resolve_session_db(cid)
			db_raw = str(db_p) if None is not db_p else ''
		return db_raw
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.register()`
	# @used-by tests/101–120/112.py::T112::t3
	# @used-by tests/101–120/112.py::T112::t4
	# @used-by tests/101–120/112.py::T112::t6
	@staticmethod
	def exec_disable(args) -> dict[str, Any]:
		try:
			_, turns_dir, cid, step = EmergencyOverrideCli.__resolve_context(args)
			revoked = EmergencyOverrideStore.revoke(turns_dir, cid, reason=str(getattr(args, 'reason', '') or ''), revoked_step=step)
			rec = revoked if None is not revoked else EmergencyOverrideStore.load(turns_dir, cid)
			r: dict[str, Any] = {'conversation_id': cid, 'record': rec, 'revoked': None is not revoked, 'valid': True}
		except EmergencyOverrideCli.__RESOLVE_ERRORS as exc:
			r = {'error': str(exc), 'revoked': False, 'valid': False}
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.register()`
	# @used-by tests/101–120/112.py::T112::t2
	# @used-by tests/101–120/112.py::T112::t3
	# @used-by tests/101–120/112.py::T112::t4
	# @used-by tests/101–120/112.py::T112::t5
	# @used-by tests/101–120/112.py::T112::t6
	# @used-by tests/101–120/112.py::T112::t7
	@staticmethod
	def exec_enable(args) -> dict[str, Any]:
		reason = ' '.join(str(getattr(args, 'reason', '') or '').strip().split())
		if EmergencyOverrideCli.__MIN_REASON_LEN > len(reason):
			r: dict[str, Any] = {'enabled': False, 'error': 'Provide --reason with at least 10 characters explaining the emergency incident', 'valid': False}
		else:
			try:
				root_p, turns_dir, cid, step = EmergencyOverrideCli.__resolve_context(args)
				rec = EmergencyOverrideStore.enable(turns_dir, cid, reason=reason, options={'activated_step': step, 'trigger_source': 'agent_cli'})
				spath = EmergencyOverrideStore.store_path(turns_dir, cid)
				rel_p = spath.relative_to(root_p).as_posix() if spath.is_relative_to(root_p) else str(spath)
				r = {'conversation_id': cid, 'enabled': True, 'record': rec, 'store_path': rel_p, 'valid': True}
			except EmergencyOverrideCli.__RESOLVE_ERRORS as exc:
				r = {'enabled': False, 'error': str(exc), 'valid': False}
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :meth:`EmergencyOverrideCli.register()`
	# @used-by tests/101–120/112.py::T112::t3
	# @used-by tests/101–120/112.py::T112::t7
	@staticmethod
	def exec_status(args) -> dict[str, Any]:
		try:
			_, turns_dir, cid, _ = EmergencyOverrideCli.__resolve_context(args)
			rec = EmergencyOverrideStore.load(turns_dir, cid)
			active = EmergencyOverrideStore.load_active(turns_dir, cid)
			r: dict[str, Any] = {'active': None is not active, 'conversation_id': cid, 'mode': 'emergency' if None is not active else 'strict', 'record': rec, 'valid': True}
		except EmergencyOverrideCli.__RESOLVE_ERRORS as exc:
			r = {'active': False, 'error': str(exc), 'mode': 'strict', 'valid': False}
		return r
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_override_group()`
	@staticmethod
	def register_commands(register_fn: Callable) -> None:
		EmergencyOverrideCli().register(register_fn)