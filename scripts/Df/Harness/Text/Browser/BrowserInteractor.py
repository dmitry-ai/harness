# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any
import json
import time
if TYPE_CHECKING:
	from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
# 2026-12-30
# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
# https://github.com/dmitry-ai/harness/issues/1325
class BrowserInteractor:
	__NAV_ERRS = ('execution context was destroyed', 'cannot find context', 'inspected target navigated', 'context with specified id')
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.exec_cli()`
	# @used-by tests/81–100/88.py::T88::t13
	# @used-by tests/81–100/88.py::T88::t14
	# @used-by tests/81–100/88.py::T88::t15
	def __init__(self, *, guard: GuardedCdp, sleep_fn: Any=None) -> None:
		self.__guard = guard
		self.__sleep = time.sleep if None is sleep_fn else sleep_fn
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.run()`
	def __exec_step(self, eval_fn: Any, idx: int, spec: tuple[str, str, dict[str, int]]) -> dict[str, Any]:
		act, expr, opts = spec
		if 'poll_ms' in opts:
			r = self.__poll_wait(eval_fn, idx, expr, opts['poll_ms'])
		else:
			raw = eval_fn(expr, timeout_ms=5000)
			exc = raw.get('exceptionDetails') if isinstance(raw, Mapping) else None
			val = (raw.get('result') or {}).get('value') if isinstance(raw, Mapping) and (None is exc) else None
			if isinstance(val, Mapping):
				r = {'action': act, 'ok': bool(val.get('ok')), 'step': idx, 'value': val.get('value')}
				if r['ok'] and 0 < opts.get('wait_ms', 0):
					self.__sleep(opts['wait_ms'] / 1000.0)
			else:
				r = {'action': act, 'ok': False, 'step': idx, 'value': str(exc or val or 'EVAL_FAILED')}
		return r
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__exec_step()`
	def __poll_wait(self, eval_fn: Any, idx: int, expr: str, timeout_ms: int) -> dict[str, Any]:
		deadline = time.monotonic() + timeout_ms / 1000.0
		r: dict[str, Any] = {'action': 'wait', 'ok': False, 'step': idx, 'value': 'TIMEOUT'}
		while True:
			try:
				raw = eval_fn(expr, timeout_ms=5000)
				val = (raw.get('result') or {}).get('value') if isinstance(raw, Mapping) and (None is raw.get('exceptionDetails')) else None
				if isinstance(val, Mapping) and (not val.get('blank')) and bool(val.get('found')):
					r = {'action': 'wait', 'ok': True, 'step': idx, 'value': True}
					break
			except RuntimeError as exc:
				if not any((t in str(exc).lower() for t in self.__NAV_ERRS)):
					raise
			if time.monotonic() >= deadline:
				break
			self.__sleep(0.15)
		return r
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.exec_cli()`
	# @used-by tests/81–100/88.py::T88::t13
	# @used-by tests/81–100/88.py::T88::t14
	# @used-by tests/81–100/88.py::T88::t15
	def run(self, url: str, steps: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
		plan = self.__compile_steps(steps)
		results: list[dict[str, Any]] = []
		with self.__guard.authenticated_session(url) as sess:
			tid = str(sess['target_id'])
			for idx, spec in enumerate(plan, 1):
				res = self.__exec_step(sess['eval'], idx, spec)
				results.append(res)
				if not res['ok']:
					break
		ok = len(results) == len(plan) and all((bool(x['ok']) for x in results))
		return {'steps': results, 'target_id': tid, 'url': url, 'valid': ok}
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__handlers()`
	@classmethod
	def __cmd_click(cls, sel: str, step: Mapping[str, Any]) -> tuple[str, dict[str, int]]:
		wait_ms = cls.__int_param(step, 'wait_ms', 0, (0, 10000))
		js = f"(()=>{{const e=document.querySelector({sel});if(!e)return{{ok:false,value:'NOT_FOUND'}};e.click();return{{ok:true,value:true}};}})()"
		return (js, {'wait_ms': wait_ms})
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__handlers()`
	@staticmethod
	def __cmd_fill(sel: str, step: Mapping[str, Any]) -> tuple[str, dict[str, int]]:
		raw = step.get('value')
		val = json.dumps('' if None is raw else str(raw))
		js = f"(()=>{{const e=document.querySelector({sel});if(!e)return{{ok:false,value:'NOT_FOUND'}};const p=Object.getPrototypeOf(e);const s=p&&Object.getOwnPropertyDescriptor(p,'value')?.set;e.focus();if(s)s.call(e,{val});else e.value={val};e.dispatchEvent(new Event('input',{{bubbles:true}}));e.dispatchEvent(new Event('change',{{bubbles:true}}));return{{ok:true,value:'FILLED'}};}})()"
		return (js, {})
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__handlers()`
	@classmethod
	def __cmd_keydown(cls, sel: str, step: Mapping[str, Any]) -> tuple[str, dict[str, int]]:
		key_raw = 'Enter' if None is step.get('key') else str(step.get('key'))
		if not key_raw:
			raise ValueError("Action 'keydown' requires a non-empty key")
		code = cls.__int_param(step, 'key_code', 13 if 'Enter' == key_raw else 0, (0, 255))
		wait_ms = cls.__int_param(step, 'wait_ms', 0, (0, 10000))
		key = json.dumps(key_raw)
		js = f"(()=>{{const e=document.querySelector({sel});if(!e)return{{ok:false,value:'NOT_FOUND'}};e.focus();const o={{bubbles:true,cancelable:true,key:{key},code:{key},keyCode:{code},which:{code}}};e.dispatchEvent(new KeyboardEvent('keydown',o));e.dispatchEvent(new KeyboardEvent('keypress',o));e.dispatchEvent(new KeyboardEvent('keyup',o));return{{ok:true,value:{key}}};}})()"
		return (js, {'wait_ms': wait_ms})
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__handlers()`
	@staticmethod
	def __cmd_read(sel: str, step: Mapping[str, Any]) -> tuple[str, dict[str, int]]:
		attr = json.dumps('' if None is step.get('attribute') else str(step.get('attribute')))
		js = f"(()=>{{const e=document.querySelector({sel});if(!e)return{{ok:false,value:'NOT_FOUND'}};const a={attr};return{{ok:true,value:a?e.getAttribute(a):(e.innerText||e.textContent||'').trim()}};}})()"
		return (js, {})
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__handlers()`
	@classmethod
	def __cmd_wait(cls, sel: str, step: Mapping[str, Any]) -> tuple[str, dict[str, int]]:
		ms = cls.__int_param(step, 'timeout_ms', 10000, (100, 10000))
		js = f"(()=>({{blank:!location.href||location.href.startsWith('about:blank'),found:!!document.querySelector({sel})}}))()"
		return (js, {'poll_ms': ms})
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.run()`
	@classmethod
	def __compile_steps(cls, steps: Sequence[Mapping[str, Any]]) -> list[tuple[str, str, dict[str, int]]]:
		if not isinstance(steps, Sequence) or isinstance(steps, (str, bytes)) or (not steps):
			raise ValueError('Non-empty list of declarative browser steps is required')
		handlers = cls.__handlers()
		plan: list[tuple[str, str, dict[str, int]]] = []
		for item in steps:
			if not isinstance(item, Mapping):
				raise ValueError('Each browser step must be a JSON object')
			act = str(item.get('action') or '').strip()
			handler = handlers.get(act)
			if None is handler:
				raise ValueError(f'Unsupported browser action: {act!r}')
			sel_raw = str(item.get('selector') or '').strip()
			if not sel_raw:
				raise ValueError(f'Action {act!r} requires a non-empty CSS selector')
			expr, opts = handler(json.dumps(sel_raw), item)
			plan.append((act, expr, opts))
		return plan
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__compile_steps()`
	@classmethod
	def __handlers(cls) -> dict[str, Any]:
		return {'click': cls.__cmd_click, 'fill': cls.__cmd_fill, 'keydown': cls.__cmd_keydown, 'read': cls.__cmd_read, 'wait': cls.__cmd_wait}
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.__cmd_click()`
	# @used-by :meth:`BrowserInteractor.__cmd_keydown()`
	# @used-by :meth:`BrowserInteractor.__cmd_wait()`
	@staticmethod
	def __int_param(step: Mapping[str, Any], key: str, default: int, bounds: tuple[int, int]) -> int:
		if key not in step or None is step[key]:
			r = default
		else:
			raw = step[key]
			if isinstance(raw, bool) or not isinstance(raw, int) or raw < bounds[0] or raw > bounds[1]:
				raise ValueError(f'Parameter {key!r} must be an integer in [{bounds[0]}, {bounds[1]}]')
			r = raw
		return r
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :meth:`BrowserInteractor.register_commands()`
	# @used-by tests/81–100/88.py::T88::t15
	@classmethod
	def exec_cli(cls, args: Any) -> dict[str, Any]:
		from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
		steps_path = Path(args.steps_file).resolve()
		raw_steps = json.loads(steps_path.read_text(encoding='utf-8'))
		spec = {'session_id': args.session_id}
		if args.chrome_profile:
			spec['chrome_profile'] = args.chrome_profile
		res = cls(guard=GuardedCdp(args.project, spec)).run(args.url, raw_steps)
		if args.consume_input and res.get('valid'):
			steps_path.unlink(missing_ok=True)
		return res
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_tool_group()`
	@classmethod
	def register_commands(cls, register: Any) -> None:
		specs = (
			('project', {'type': Path}),
			('--url', {'required': True, 'help': 'Target authenticated URL'}),
			('--steps-file', {'type': Path, 'required': True, 'help': 'UTF-8 JSON file with declarative DOM steps'}),
			('--session-id', {'default': 'chrome-default', 'help': 'Verified browser session ID (default: chrome-default)'}),
			('--chrome-profile', {'help': 'Optional explicit Chrome profile directory'}),
			('--consume-input', {'action': 'store_true', 'help': 'Delete steps file after verified completion'})
		)
		register('browser-interact', 'Execute declarative DOM actions in an isolated GuardedCdp dedicated Chrome window', specs, cls.exec_cli, exit_code_fn=lambda res: 0 if res.get('valid') else 2)