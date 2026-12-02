# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Harness.Gate.LiteModeAuthorizationSpecification import LiteModeAuthorizationSpecification
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
from Df.Harness.lib.completion_core import dfh_active_turn, dfh_native_scan, dfh_turn_key, dfh_turns_folder
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir
from Df.Harness.lib.runtime_cache import dfh_skip_shell_violations
import json
import sqlite3
# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_builtins()`
class LiteOverrideCli:
	__MIN_REASON_LEN = 10
	__RESOLVE_ERRORS = (OSError, RuntimeError, ValueError, sqlite3.Error)
	# @used-by :meth:`LiteOverrideCli.__exec_lite_enable()`
	@staticmethod
	def __activate_if_consented(root_p: Path, cid: str, turn_key: str, turn: dict[str, Any], state: dict[str, Any] | None, reason: str) -> dict[str, Any]:
		consent = LiteModeAuthorizationSpecification.find_consent(turn, state)
		if None is consent:
			r: dict[str, Any] = {'conversation_id': cid, 'enabled': False, 'error': 'Explicit affirmative user consent for one-shot lite override was not found in active turn clarifications or requests', 'turn_key': turn_key, 'valid': False}
		else:
			turns_dir = dfh_turns_folder(root_p)
			lease = LiteOverrideStore.enable(turns_dir, cid, turn_key, consent=consent, reason=reason)
			lpath = LiteOverrideStore.lease_path(turns_dir, turn_key)
			rel_path = lpath.relative_to(root_p).as_posix() if lpath.is_relative_to(root_p) else str(lpath)
			r = {'conversation_id': cid, 'enabled': True, 'lease': lease, 'lease_path': rel_path, 'turn_key': turn_key, 'valid': True}
		return r
	# @used-by :meth:`LiteOverrideCli.register()`
	@staticmethod
	def __exec_lite_disable(args) -> dict[str, Any]:
		try:
			root_p, cid, turn_key, _, _ = LiteOverrideCli.__resolve_active_context(args, load_state=False)
			turns_dir = dfh_turns_folder(root_p)
			revoked = LiteOverrideStore.revoke(turns_dir, cid, turn_key, reason=str(getattr(args, 'reason', '') or ''))
			lease = revoked if None is not revoked else LiteOverrideStore.load_lease(turns_dir, turn_key)
			r: dict[str, Any] = {'conversation_id': cid, 'lease': lease, 'revoked': None is not revoked, 'turn_key': turn_key, 'valid': True}
		except LiteOverrideCli.__RESOLVE_ERRORS as exc:
			r = {'error': str(exc), 'revoked': False, 'valid': False}
		return r
	# @used-by :meth:`LiteOverrideCli.register()`
	@staticmethod
	def __exec_lite_enable(args) -> dict[str, Any]:
		reason = ' '.join(str(getattr(args, 'reason', '') or '').strip().split())
		if LiteOverrideCli.__MIN_REASON_LEN > len(reason):
			r: dict[str, Any] = {'enabled': False, 'error': 'Provide --reason with at least 10 characters explaining the Harness gate loop or deadlock', 'valid': False}
		else:
			try:
				root_p, cid, turn_key, turn, state = LiteOverrideCli.__resolve_active_context(args, load_state=True)
				r = LiteOverrideCli.__activate_if_consented(root_p, cid, turn_key, turn, state, reason)
			except LiteOverrideCli.__RESOLVE_ERRORS as exc:
				r = {'enabled': False, 'error': str(exc), 'valid': False}
		return r
	# @used-by :meth:`LiteOverrideCli.register()`
	@staticmethod
	def __exec_lite_status(args) -> dict[str, Any]:
		try:
			root_p, cid, turn_key, _, _ = LiteOverrideCli.__resolve_active_context(args, load_state=False)
			turns_dir = dfh_turns_folder(root_p)
			lease = LiteOverrideStore.load_lease(turns_dir, turn_key)
			effective = LiteOverrideStore.load_effective_lease(turns_dir, cid, turn_key)
			r: dict[str, Any] = {'active': None is not effective, 'conversation_id': cid, 'lease': lease, 'mode': 'lite' if None is not effective else 'strict', 'turn_key': turn_key, 'valid': True}
		except LiteOverrideCli.__RESOLVE_ERRORS as exc:
			r = {'active': False, 'error': str(exc), 'mode': 'strict', 'valid': False}
		return r
	# @used-by :meth:`LiteOverrideCli.__resolve_active_context()`
	@staticmethod
	def __read_turn_state_readonly(root_p: Path, turn_key: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		path = dfh_turns_folder(root_p) / f'{turn_key}.json'
		if path.is_file():
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
				r = data if isinstance(data, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`LiteOverrideCli.__exec_lite_disable()`
	# @used-by :meth:`LiteOverrideCli.__exec_lite_enable()`
	# @used-by :meth:`LiteOverrideCli.__exec_lite_status()`
	@staticmethod
	def __resolve_active_context(args, *, load_state: bool=False) -> tuple[Path, str, str, dict[str, Any], dict[str, Any] | None]:
		from agent_tools.source_grounding import read_only_grounding
		root_p = dfh_canonicalize_root_dir(args.project, dfh_load_registry())
		plat, conv, backend = (getattr(args, 'platform', None), getattr(args, 'conversation', None), getattr(args, 'backend', None))
		with read_only_grounding(), dfh_skip_shell_violations():
			native = dfh_native_scan(root_p, conv, platform=plat, backend=backend)
			turn = dfh_active_turn(native)
			if None is turn:
				raise ValueError('No active primary native user turn found')
			turn_key = dfh_turn_key(native, turn)
			state = LiteOverrideCli.__read_turn_state_readonly(root_p, turn_key) if load_state else None
		return (root_p, str(native['conversation_id']), turn_key, turn, state)
	# @used-by :meth:`LiteOverrideCli.register_commands()`
	def register(self, register_fn: Callable) -> None:
		common = (('project', {'type': Path}), ('--conversation', {'help': 'Actual current native conversation UUID; Codex can use CODEX_THREAD_ID'}), ('--backend', {'type': Path, 'help': 'Optional explicit native backend directory override'}), ('--journal', {'type': Path, 'help': 'Optional explicit journal directory override'}))
		register_fn('lite-disable', 'Revoke an active or prepared one-shot lite override lease for the current turn', (*common, ('--reason', {'default': '', 'help': 'Optional audit reason for revoking the one-shot lite lease'})), LiteOverrideCli.__exec_lite_disable, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
		register_fn('lite-enable', 'Enable a user-authorized one-shot lite override lease for the current active turn', (*common, ('--reason', {'required': True, 'help': 'Explicit explanation (>= 10 chars) of the Harness gate loop or deadlock'})), LiteOverrideCli.__exec_lite_enable, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
		register_fn('lite-status', 'Inspect effective strict/lite mode and lease status for the current active turn', common, LiteOverrideCli.__exec_lite_status, exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_builtins()`
	@staticmethod
	def register_commands(register_fn: Callable) -> None:
		LiteOverrideCli().register(register_fn)