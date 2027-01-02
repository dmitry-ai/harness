# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import re
import time
# 2026-12-31
# "Implement AdvisoryBus with covered PreInvocation drain":
# https://github.com/dmitry-ai/harness/issues/1494
class AdvisoryBus:
	LOCK_TIMEOUT_SECONDS = 1.5
	OVERRIDE_ENV = 'HARNESS_ADVISED_OVERRIDE'
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1560
	# @used-by :meth:`AdvisoryBus.__record()`
	@staticmethod
	def __build_row(rid: str, clean_hint: str, meta: tuple[str, str]) -> dict[str, str]:
		row = {'hint': clean_hint, 'override_reason': meta[0], 'rule_id': rid, 'ts': time.strftime('%Y-%m-%dT%H:%M:%S+00:00', time.gmtime())}
		if meta[1]:
			row['dedupe_key'] = meta[1]
		return row
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`AdvisoryBus.__record()`
	# @used-by :meth:`AdvisoryBus.publish_item_for_payload()`
	@staticmethod
	def __format_hint(rule_id: str, hint: str) -> str:
		return f'[HARNESS HINT] ({rule_id}): {hint}'
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`AdvisoryBus.__read_rows()`
	# @used-by :meth:`AdvisoryBus.__record()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1560
	# @used-by :meth:`AdvisoryBus.__record()`
	@staticmethod
	def __matches_row(row: Mapping[str, Any], rid: str, meta: tuple[str, str]) -> bool:
		return str(row.get('rule_id') or '') == rid and str(row.get('override_reason') or '') == meta[0] and str(row.get('dedupe_key') or '') == meta[1]
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`AdvisoryBus.__record()`
	@staticmethod
	def __read_rows(path: Path) -> list[dict[str, Any]]:
		rows: list[dict[str, Any]] = []
		if path.is_file() and (not AdvisoryBus.__is_link(path)):
			try:
				for raw in path.read_bytes().split(b'\n'):
					if raw.strip():
						parsed = json.loads(raw.decode('utf-8'))
						if isinstance(parsed, dict):
							rows.append(parsed)
			except (OSError, UnicodeDecodeError, ValueError):
				rows = []
		return rows
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`AdvisoryBus.publish()`
	# @used-by :meth:`AdvisoryBus.publish_item()`
	# @used-by :meth:`AdvisoryBus.publish_item_for_payload()`
	@classmethod
	def __record(cls, target: tuple[Path, str], rule_id: str, hint: str, meta: tuple[str, str]=('', '')) -> dict[str, Any]:
		turns_dir, turn_key = target
		# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
		# https://github.com/dmitry-ai/harness/issues/1560
		rid, clean_hint = (str(rule_id or '').strip() or 'ADVISORY', str(hint or '').strip())
		clean_meta = (str(meta[0] or '').strip(), str(meta[1] or '').strip())
		adv_p = cls.advisories_path(turns_dir, turn_key)
		lock_p = turns_dir / f'{cls.__safe_key(turn_key)}-advisories.lock'
		emitted = True
		if turns_dir.is_dir() and (not cls.__is_link(adv_p)) and (not cls.__is_link(lock_p)):
			try:
				with dfh_locked(lock_p, timeout=cls.LOCK_TIMEOUT_SECONDS):
					rows = cls.__read_rows(adv_p)
					emitted = not any((cls.__matches_row(row, rid, clean_meta) for row in rows))
					if emitted:
						rows.append(cls.__build_row(rid, clean_hint, clean_meta))
						payload = ''.join((json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n' for row in rows)).encode('utf-8')
						dfh_replace_bytes(adv_p, payload)
			except (OSError, TimeoutError):
				emitted = True
		return {'decision': 'allow', 'reason': cls.__format_hint(rid, clean_hint)} if emitted else {'decision': 'allow'}
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`AdvisoryBus.__record()`
	# @used-by :meth:`AdvisoryBus.advisories_path()`
	# @used-by :meth:`AdvisoryBus.cursor_path()`
	@classmethod
	def __safe_key(cls, turn_key: str) -> str:
		return cls.__SAFE_KEY_RE.sub('_', str(turn_key or '').strip()).strip('_') or 'turn'
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`AdvisoryBus.__record()`
	# @used-by tests/201–220/210.py::T210::t1
	# @used-by tests/201–220/210.py::T210::t14
	# @used-by tests/201–220/210.py::T210::t2
	# @used-by tests/201–220/216.py::T216::t4
	# @used-by tests/201–220/216.py::T216::t5
	# @used-by tests/201–220/216.py::T216::t7
	# @used-by tests/201–220/217.py::T217::t2
	# @used-by tests/201–220/217.py::T217::t3
	# @used-by tests/201–220/219.py::T219::t1
	# @used-by tests/201–220/219.py::T219::t3
	# @used-by tests/201–220/219.py::T219::t4
	# @used-by tests/201–220/219.py::T219::t5
	# @used-by tests/201–220/220.py::T220::t1
	# @used-by tests/201–220/220.py::T220::t3
	# @used-by tests/201–220/220.py::T220::t4
	# @used-by tests/201–220/220.py::T220::t5
	# @used-by tests/221–240/237.py::T237::t5
	@classmethod
	def advisories_path(cls, turns_dir: Path, turn_key: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_key(turn_key)}-advisories.jsonl'
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by tests/201–220/210.py::T210::t4
	@classmethod
	def cursor_path(cls, turns_dir: Path, turn_key: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_key(turn_key)}-advisories.cursor'
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`Df.Harness.Hook.PreInvocationGate.PreInvocationGate.__format_begin_response()`
	# @used-by tests/201–220/210.py::T210::t6
	# @used-by tests/221–240/230.py::T230::t2
	# @used-by tests/221–240/230.py::T230::t4
	# @used-by tests/221–240/230.py::T230::t5
	# @used-by tests/221–240/230.py::T230::t7
	# @used-by tests/221–240/230.py::T230::t8
	@staticmethod
	def drain(turns_dir: Path, turn_key: str) -> list[dict[str, Any]]:
		import pre_invocation_oc_fast
		return pre_invocation_oc_fast.drain_advisories_fast(Path(turns_dir), turn_key)
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops.dfh_format_turn_begin_message()`
	@staticmethod
	def format_advisory_tail(records: Sequence[Mapping[str, Any]]) -> str:
		parts = [f"[HARNESS ADVISORY] ({row.get('rule_id') or 'ADVISORY'}): {row.get('hint') or ''}" for row in records if isinstance(row, Mapping) and str(row.get('hint') or '').strip()]
		return f" {' | '.join(parts)}" if parts else ''
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__maybe_soft_redirect()`
	# @used-by tests/201–220/210.py::T210::t2
	@classmethod
	def parse_override(cls, cmd: str, *, env: Mapping[str, str] | None=None) -> str:
		r = str((env or {}).get(cls.OVERRIDE_ENV) or '').strip()
		if (not r) and isinstance(cmd, str) and cls.OVERRIDE_ENV in cmd:
			from Df.Harness.Command.CommandParser import CommandParser
			invs = CommandParser.parse_all(cmd)
			for inv in invs:
				val = str(dict(inv.env_overrides or ()).get(cls.OVERRIDE_ENV) or '').strip()
				if val:
					r = val
					break
			if not r:
				bindings = CommandParser.extract_local_bindings(cmd)
				r = str((bindings.get('env') or {}).get(cls.OVERRIDE_ENV) or '').strip()
		return r
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.__publish_advisory()`
	# @used-by :meth:`Df.Harness.Hook.StopGate.StopGate.__evaluate_synthetic_spoof()`
	# @used-by tests/201–220/210.py::T210::t1
	# @used-by tests/201–220/210.py::T210::t3
	# @used-by tests/201–220/210.py::T210::t5
	# @used-by tests/201–220/210.py::T210::t6
	# @used-by tests/201–220/210.py::T210::t7
	# @used-by tests/201–220/210.py::T210::t8
	@classmethod
	def publish(cls, turns_dir: Path, turn_key: str, rule_id: str, hint: str) -> dict[str, Any]:
		# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
		# https://github.com/dmitry-ai/harness/issues/1560
		return cls.__record((Path(turns_dir), turn_key), rule_id, hint, ('', ''))
	# 2026-12-31
	# "Implement AdvisoryBus with covered PreInvocation drain":
	# https://github.com/dmitry-ai/harness/issues/1494
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.flush_deferred_advisories()`
	# @used-by tests/201–220/210.py::T210::t2
	@classmethod
	def publish_for_payload(cls, payload: Mapping[str, Any] | None, rule_id: str, hint: str, *, override_reason: str='') -> dict[str, Any]:
		# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
		# https://github.com/dmitry-ai/harness/issues/1560
		return cls.publish_item_for_payload(payload, {'hint': hint, 'override_reason': override_reason, 'rule_id': rule_id})
	# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1560
	# @used-by tests/201–220/210.py::T210::t14
	# @used-by tests/201–220/210.py::T210::t15
	# @used-by tests/201–220/210.py::T210::t16
	@classmethod
	def publish_item(cls, turns_dir: Path, turn_key: str, item: Mapping[str, Any]) -> dict[str, Any]:
		return cls.__record((Path(turns_dir), turn_key), str(item.get('rule_id') or ''), str(item.get('hint') or ''), (str(item.get('override_reason') or ''), str(item.get('dedupe_key') or '')))
	# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1560
	# @used-by :meth:`AdvisoryBus.publish_for_payload()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.flush_deferred_advisories()`
	# @used-by tests/201–220/210.py::T210::t14
	@classmethod
	def publish_item_for_payload(cls, payload: Mapping[str, Any] | None, item: Mapping[str, Any]) -> dict[str, Any]:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		bind = ActiveTurnPointer.resolve_turn_context(payload) if isinstance(payload, Mapping) and payload else None
		rid, hint = (str(item.get('rule_id') or ''), str(item.get('hint') or ''))
		meta = (str(item.get('override_reason') or ''), str(item.get('dedupe_key') or ''))
		if None is not bind and bind.get('turns_dir') and bind.get('turn_key'):
			r = cls.__record((Path(bind['turns_dir']), str(bind['turn_key'])), rid, hint, meta)
		else:
			r = {'decision': 'allow', 'reason': cls.__format_hint(rid.strip() or 'ADVISORY', hint.strip())}
		return r