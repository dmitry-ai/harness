# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.lib.completion_core import dfh_env_conversation_id, dfh_turns_folder
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.runtime_context import dfh_platform_name
from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
import json
import os
import sqlite3
import sys
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_cli_group()`
class FreestyleOverrideCli:
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	AGENT_ENV_KEYS = ('ANTIGRAVITY_AGENT', 'ANTIGRAVITY_CONVERSATION_ID', 'ANTIGRAVITY_TRAJECTORY_ID', 'CODEX_SANDBOX', 'CODEX_THREAD_ID', 'HARNESS_AGENT_GIT', 'OPENCODE_INSTANCE', 'OPENCODE_SESSION_ID', 'SKY_CUA_NATIVE_PIPE', 'UPWORK_AGENT_GIT')
	__ACTIVE_TURN_STATUSES = frozenset({'open', 'preparation_unverified', 'prepared'})
	__NON_PRIMARY_ROLES = frozenset({'arch', 'arch-auditor', 'arch-strategist', 'child', 'freestyle-oracle', 'strategist', 'upwork-aa'})
	__RESOLVE_ERRORS = (OSError, RuntimeError, ValueError, sqlite3.Error)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.register_commands()`
	def register(self, register_fn: Callable) -> None:
		common = (('project', {'type': Path}), ('--conversation', {'help': 'Actual current native conversation UUID or OpenCode session ID'}), ('--backend', {'type': Path, 'help': 'Optional explicit native backend directory override'}))
		exit_fn = lambda res: 0 if res.get('valid') else 2
		register_fn('freestyle-disable', 'Revoke active analytical Freestyle Mode for the current primary conversation', (*common, ('--reason', {'default': '', 'help': 'Optional audit reason for revoking Freestyle Mode'})), FreestyleOverrideCli.exec_disable, exit_code_fn=exit_fn)
		register_fn('freestyle-enable', 'Activate analytical Freestyle Mode from an interactive user terminal (blocked inside agent turns)', (*common, ('--reason', {'default': 'User CLI freestyle activation', 'help': 'Optional reason for enabling Freestyle Mode'})), FreestyleOverrideCli.exec_enable, exit_code_fn=exit_fn)
		register_fn('freestyle-status', 'Inspect analytical Freestyle Mode status for the current primary conversation', common, FreestyleOverrideCli.exec_status, exit_code_fn=exit_fn)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__is_active_open_turn()`
	@staticmethod
	def __candidate_turns_dirs(turns_dir: Path, ptr: Mapping[str, Any] | None) -> list[Path]:
		dirs = [turns_dir]
		if isinstance(ptr, Mapping):
			raw_td = str(ptr.get('turns_dir') or '').strip()
			if raw_td and Path(raw_td).is_dir() and Path(raw_td) not in dirs:
				dirs.append(Path(raw_td))
			h_raw = str(ptr.get('handoff_target_root') or '').strip()
			if h_raw and Path(h_raw).is_dir():
				h_dir = dfh_turns_folder(Path(h_raw).resolve())
				if h_dir.is_dir() and h_dir not in dirs:
					dirs.append(h_dir)
		return dirs
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__verify_user_cli_enable()`
	@classmethod
	def __has_agent_env(cls) -> bool:
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		return any((bool(str(os.environ.get(k) or '').strip()) for k in cls.AGENT_ENV_KEYS))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__is_non_primary()`
	@staticmethod
	def __has_configured_parent(cid: str, adapter: str, be_raw: str) -> bool:
		if be_raw:
			r = bool(HookWorkspaceLocator.summary_parent_cid(Path(be_raw), cid))
		else:
			parent = TurnScopeResolver.resolve_primary_cid(adapter, cid)
			r = bool(parent) and parent.lower() != cid.lower()
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__verify_user_cli_enable()`
	@classmethod
	def __is_active_open_turn(cls, turns_dir: Path, cid: str) -> bool:
		from Df.Harness.lib.hook_runtime_ops import dfh_find_open_turn_state_for_session
		ptr = ActiveTurnPointer.read(turns_dir, cid)
		tk = str(ptr.get('turn_key') or '').strip() if isinstance(ptr, Mapping) else ''
		r = False
		for cdir in cls.__candidate_turns_dirs(turns_dir, ptr):
			st = cls.__read_state_json(cdir / f'{tk}.json') if tk else None
			if (isinstance(st, Mapping) and str(st.get('status') or '').strip().lower() in cls.__ACTIVE_TURN_STATUSES) or None is not dfh_find_open_turn_state_for_session(cdir, cid, include_prepared=True):
				r = True
				break
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__resolve_context()`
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
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__resolve_context()`
	@classmethod
	def __latest_step_from_pointer(cls, turns_dir: Path, cid: str) -> int | None:
		ptr = ActiveTurnPointer.read(turns_dir, cid)
		r: int | None = None
		if isinstance(ptr, Mapping):
			raw_td = str(ptr.get('turns_dir') or '').strip()
			st_dir = Path(raw_td) if raw_td and Path(raw_td).is_dir() else turns_dir
			tk = str(ptr.get('turn_key') or '').strip()
			st = cls.__read_state_json(st_dir / f'{tk}.json') if tk else None
			st_step = st.get('native_start_step') if isinstance(st, Mapping) else None
			ptr_step = ptr.get('native_start_step')
			r = st_step if int is type(st_step) else (ptr_step if int is type(ptr_step) else None)
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__is_active_open_turn()`
	# @used-by :meth:`FreestyleOverrideCli.__latest_step_from_pointer()`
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
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__resolve_context()`
	@staticmethod
	def __resolve_cid_and_adapter(args) -> tuple[str, str]:
		eff_plat = dfh_platform_name(getattr(args, 'platform', None))
		adapter = dfh_platform_adapter_name(eff_plat)
		cid = str(getattr(args, 'conversation', None) or dfh_env_conversation_id(adapter) or '').strip()
		if not cid:
			raise ValueError('Select the active primary conversation via --conversation <uuid-or-session-id>')
		return (cid, 'opencode' if cid.startswith('ses_') else adapter)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.exec_disable()`
	# @used-by :meth:`FreestyleOverrideCli.exec_enable()`
	# @used-by :meth:`FreestyleOverrideCli.exec_status()`
	@classmethod
	def __resolve_context(cls, args) -> tuple[Path, Path, str, int | None]:
		unwrapped = HookWorkspaceLocator.unwrap_project_root(Path(args.project).resolve())
		root_p = dfh_canonicalize_root_dir(unwrapped, dfh_load_registry())
		turns_dir = dfh_turns_folder(root_p)
		cid, adapter = cls.__resolve_cid_and_adapter(args)
		if cls.__is_non_primary(root_p, cid, adapter, args):
			raise ValueError('Freestyle Mode CLI is restricted to primary conversations')
		return (root_p, turns_dir, cid, cls.__latest_step_from_pointer(turns_dir, cid))
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__is_non_primary()`
	@staticmethod
	def __resolve_oc_db(cid: str, adapter: str, ptr: Mapping[str, Any] | None, be_raw: str) -> str:
		db_raw = str((ptr or {}).get('db_path') or '').strip()
		if (not db_raw) and 'opencode' == adapter and (not be_raw):
			from Df.Harness.lib.oc_db import dfh_oc_resolve_session_db
			db_p, _, _ = dfh_oc_resolve_session_db(cid)
			db_raw = str(db_p) if None is not db_p else ''
		return db_raw
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.exec_enable()`
	@classmethod
	def __verify_user_cli_enable(cls, turns_dir: Path, cid: str) -> None:
		# 2026-12-31
		# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
		# https://github.com/dmitry-ai/harness/issues/1474
		if cls.__has_agent_env():
			raise ValueError('freestyle-enable is forbidden inside agent shell environments; only the user may activate /df--freestyle')
		if not cls._is_user_tty():
			from Df.Harness.Git.AgentContextDetector import AgentContextDetector
			if AgentContextDetector().detect():
				raise ValueError('freestyle-enable is forbidden inside agent shell environments; only the user may activate /df--freestyle')
			if cls.__is_active_open_turn(turns_dir, cid):
				raise ValueError('freestyle-enable requires an interactive user terminal while an agent turn is open')
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.__verify_user_cli_enable()`
	# @used-by tests/141–160/145.py::T145::t12
	@staticmethod
	def _is_user_tty() -> bool:
		return bool(getattr(sys.stdin, 'isatty', lambda: False)() and getattr(sys.stdout, 'isatty', lambda: False)())
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.register()`
	# @used-by tests/141–160/145.py::T145::t8
	@classmethod
	def exec_disable(cls, args) -> dict[str, Any]:
		try:
			_, turns_dir, cid, step = cls.__resolve_context(args)
			revoked = FreestyleOverrideStore.revoke(turns_dir, cid, reason=str(getattr(args, 'reason', '') or ''), revoked_step=step)
			rec = revoked if None is not revoked else FreestyleOverrideStore.load(turns_dir, cid)
			r: dict[str, Any] = {'conversation_id': cid, 'record': rec, 'revoked': None is not revoked, 'valid': True}
		except cls.__RESOLVE_ERRORS as exc:
			r = {'error': str(exc), 'revoked': False, 'valid': False}
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.register()`
	# @used-by tests/141–160/145.py::T145::t11
	# @used-by tests/141–160/145.py::T145::t7
	# @used-by tests/141–160/145.py::T145::t8
	# @used-by tests/201–220/206.py::T206::t4
	@classmethod
	def exec_enable(cls, args) -> dict[str, Any]:
		reason = ' '.join(str(getattr(args, 'reason', '') or 'User CLI freestyle activation').strip().split()) or 'User CLI freestyle activation'
		try:
			root_p, turns_dir, cid, step = cls.__resolve_context(args)
			cls.__verify_user_cli_enable(turns_dir, cid)
			rec = FreestyleOverrideStore.enable(turns_dir, cid, reason=reason, options={'activated_step': step, 'trigger_source': 'user_cli'})
			spath = FreestyleOverrideStore.store_path(turns_dir, cid)
			rel_p = spath.relative_to(root_p).as_posix() if spath.is_relative_to(root_p) else str(spath)
			r: dict[str, Any] = {'conversation_id': cid, 'enabled': True, 'record': rec, 'store_path': rel_p, 'valid': True}
		except cls.__RESOLVE_ERRORS as exc:
			r = {'enabled': False, 'error': str(exc), 'valid': False}
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`FreestyleOverrideCli.register()`
	# @used-by tests/141–160/145.py::T145::t8
	@classmethod
	def exec_status(cls, args) -> dict[str, Any]:
		try:
			_, turns_dir, cid, _ = cls.__resolve_context(args)
			rec = FreestyleOverrideStore.load(turns_dir, cid)
			active = FreestyleOverrideStore.load_active(turns_dir, cid)
			r: dict[str, Any] = {'active': None is not active, 'conversation_id': cid, 'mode': 'freestyle' if None is not active else 'strict', 'record': rec, 'valid': True}
		except cls.__RESOLVE_ERRORS as exc:
			r = {'active': False, 'error': str(exc), 'mode': 'strict', 'valid': False}
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_override_group()`
	@staticmethod
	def register_commands(register_fn: Callable) -> None:
		FreestyleOverrideCli().register(register_fn)