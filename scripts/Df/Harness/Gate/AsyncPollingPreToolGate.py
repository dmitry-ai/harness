# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
import json
import re
# 2026-12-31
# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
# https://github.com/dmitry-ai/harness/issues/1566
class AsyncPollingPreToolGate:
	ASPECT_ID = HarnessGateSpecs.ASYNC_POLLING_ASPECT_ID
	MAX_POLLS_PER_WINDOW = 3
	NAME = 'EXEC-4-POLLING-GATE'
	PRIORITY = 96
	TOOLS = frozenset({'manage_subagents', 'manage_task'})
	__DENIED_MARKER = 'tool call denied by pre-tool hook'
	__NON_PROGRESS_TOOLS = frozenset({'manage_subagents', 'manage_task', 'update_focus', 'update_steps'})
	__POLL_ACTIONS = frozenset({'list', 'status'})
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :func:`agent_tools.gates.async_polling.check()`
	# @used-by tests/221–240/231.py::T231::t1
	# @used-by tests/221–240/231.py::T231::t2
	# @used-by tests/221–240/231.py::T231::t3
	# @used-by tests/221–240/231.py::T231::t5
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		act = str((args or {}).get('Action') or '').strip().lower()
		if name in AsyncPollingPreToolGate.TOOLS and act in AsyncPollingPreToolGate.__POLL_ACTIONS:
			scope = AsyncPollingPreToolGate.__resolve_scope(payload or {})
			if None is not scope:
				r = AsyncPollingPreToolGate.__evaluate_window(scope, name, act)
		return r
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__update_state_for_row()`
	@classmethod
	def __apply_generic_row(cls, row: Mapping[str, Any], state: dict[str, Any]) -> None:
		cname = state['pending_calls'].pop(0) if state['pending_calls'] else ''
		denied = cls.__DENIED_MARKER in str(row.get('content') or '').lower()
		if (not denied) and cname and cname not in cls.__NON_PROGRESS_TOOLS:
			state['polls'] = 0
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__scan_delta()`
	@classmethod
	def __apply_row(cls, raw: bytes, state: dict[str, Any]) -> None:
		if raw.strip():
			try:
				row = json.loads(raw.decode('utf-8'))
			except (UnicodeDecodeError, ValueError):
				row = None
			if isinstance(row, Mapping):
				cls.__update_state_for_row(row, state)
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.check()`
	@classmethod
	def __evaluate_window(cls, scope: tuple[Path, str, Path], name: str, act: str) -> str | None:
		turns_dir, safe_key, t_path = scope
		cur_p = cls.cursor_file_path(turns_dir, safe_key)
		lock_p = cur_p.with_suffix('.lock')
		r: str | None = None
		try:
			cur_p.parent.mkdir(parents=True, exist_ok=True)
			if (not cls.__is_link(cur_p.parent)) and (not cls.__is_link(lock_p)) and (not cls.__is_link(cur_p)):
				from Df.Harness.lib.storage import dfh_locked
				with dfh_locked(lock_p, timeout=5.0):
					r = cls.__step_locked(cur_p, t_path, name, act)
		except OSError:
			r = None
		return r
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__evaluate_window()`
	# @used-by :meth:`AsyncPollingPreToolGate.__load_cursor()`
	# @used-by :meth:`AsyncPollingPreToolGate.__resolve_scope()`
	# @used-by :meth:`AsyncPollingPreToolGate.__save_cursor()`
	# @used-by :meth:`AsyncPollingPreToolGate.__scan_delta()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__step_locked()`
	@classmethod
	def __load_cursor(cls, cur_p: Path, t_path: Path) -> dict[str, Any]:
		t_str = str(t_path)
		r: dict[str, Any] = {'offset': 0, 'pending_calls': [], 'polls': 0, 't_path': t_str}
		if cur_p.is_file() and (not cls.__is_link(cur_p)):
			try:
				raw = json.loads(cur_p.read_bytes().decode('utf-8'))
				if isinstance(raw, dict) and str(raw.get('t_path') or '') == t_str:
					raw_p = raw.get('pending_calls')
					pending = [str(x) for x in raw_p[-32:]] if isinstance(raw_p, list) else []
					r = {'offset': max(0, int(raw.get('offset') or 0)), 'pending_calls': pending, 'polls': max(0, int(raw.get('polls') or 0)), 't_path': t_str}
			except (OSError, UnicodeDecodeError, ValueError):
				pass
		return r
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.check()`
	@classmethod
	def __resolve_scope(cls, payload: Mapping[str, Any]) -> tuple[Path, str, Path] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		r: tuple[Path, str, Path] | None = None
		binding = ActiveTurnPointer.resolve_turn_context(dict(payload))
		if isinstance(binding, Mapping) and binding.get('turns_dir'):
			t_raw = str(payload.get('transcriptPath') or binding.get('t_path') or '').strip()
			if t_raw:
				t_path = Path(t_raw)
				if 'transcript.jsonl' == t_path.name and (t_path.parent / 'transcript_full.jsonl').is_file():
					t_path = t_path.parent / 'transcript_full.jsonl'
				if t_path.is_file() and (not cls.__is_link(t_path)):
					key_raw = str(binding.get('turn_key') or binding.get('session_id') or 'turn').strip()
					safe_key = cls.__SAFE_KEY_RE.sub('_', key_raw).strip('_') or 'turn'
					r = (Path(binding['turns_dir']), safe_key, t_path.resolve())
		return r
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__step_locked()`
	@classmethod
	def __save_cursor(cls, cur_p: Path, state: Mapping[str, Any]) -> None:
		if (not cls.__is_link(cur_p.parent)) and (not cls.__is_link(cur_p)):
			from Df.Harness.lib.storage import dfh_replace_bytes
			dfh_replace_bytes(cur_p, json.dumps(dict(state), ensure_ascii=False, sort_keys=True).encode('utf-8'))
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__step_locked()`
	@classmethod
	def __scan_delta(cls, t_path: Path, state: dict[str, Any]) -> None:
		try:
			size = t_path.stat().st_size
			if size < int(state['offset']):
				state.update({'offset': 0, 'pending_calls': [], 'polls': 0})
			if size > int(state['offset']) and (not cls.__is_link(t_path)):
				pos, carry = (int(state['offset']), b'')
				with t_path.open('rb') as fh:
					fh.seek(pos)
					while chunk := fh.read(65536):
						parts = (carry + chunk).split(b'\n')
						carry = parts.pop()
						for raw in parts:
							pos += len(raw) + 1
							cls.__apply_row(raw, state)
				state['offset'] = pos
		except OSError:
			pass
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__evaluate_window()`
	@classmethod
	def __step_locked(cls, cur_p: Path, t_path: Path, name: str, act: str) -> str | None:
		state = cls.__load_cursor(cur_p, t_path)
		cls.__scan_delta(t_path, state)
		if cls.MAX_POLLS_PER_WINDOW <= int(state['polls']):
			cls.__save_cursor(cur_p, state)
			r: str | None = f'EXEC-4-POLLING-GATE: Diagnostic {name}({act}) limit ({cls.MAX_POLLS_PER_WINDOW}) reached in the current wait window without a new external event. Yield control with one truthful wait status line (or use kill/send_input) and wait for the reactive host notification.'
		else:
			state['polls'] = int(state['polls']) + 1
			cls.__save_cursor(cur_p, state)
			r = None
		return r
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__apply_row()`
	@classmethod
	def __update_state_for_row(cls, row: Mapping[str, Any], state: dict[str, Any]) -> None:
		rtype = str(row.get('type') or '')
		if 'PLANNER_RESPONSE' == rtype:
			calls = [str(c.get('name') or '') for c in (row.get('tool_calls') or ()) if isinstance(c, Mapping)]
			if calls:
				state['pending_calls'] = calls[-32:]
		elif 'USER_INPUT' == rtype:
			state.update({'pending_calls': [], 'polls': 0})
		elif 'GENERIC' == rtype:
			cls.__apply_generic_row(row, state)
		elif rtype in ('EPHEMERAL_MESSAGE', 'SYSTEM_MESSAGE', 'system'):
			from Df.Harness.Hook.ActiveWaitStopGuard import ActiveWaitStopGuard
			if ActiveWaitStopGuard.is_external_event_row(row):
				state.update({'pending_calls': [], 'polls': 0})
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`AsyncPollingPreToolGate.__evaluate_window()`
	# @used-by tests/221–240/231.py::T231::t5
	@classmethod
	def cursor_file_path(cls, turns_dir: Path, safe_key: str) -> Path:
		return Path(turns_dir) / 'polling-guards' / f'{safe_key}.json'