# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from typing import Any
# 2026-12-27
# "Isolate CDP agent targets in dedicated Chrome windows":
# https://github.com/dmitry-ai/harness/issues/1103
class DedicatedWindowTargetCreator:
	OPENER_WINDOW_FEATURES = 'noopener,popup=yes,width=1280,height=900'
	TARGET_MODE = 'dedicated_window_target'
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`DedicatedWindowTargetCreator.create_isolated_target()`
	@classmethod
	def __build_chain(cls, mux: Any, url: str, profile_ctx: Mapping[str, Any], callbacks: Mapping[str, Any]) -> list[tuple[str, Callable[[], tuple[str, object]]]]:
		verified_ctx, in_default = (profile_ctx.get('verified_ctx'), bool(profile_ctx.get('in_default')))
		anchor_tid, bg = (profile_ctx.get('anchor_tid'), bool(profile_ctx.get('background', True)))
		allow_opener = bool(profile_ctx.get('allow_opener', True))
		broker_fn, direct_fn = (callbacks.get('broker'), callbacks.get('direct'))
		opener_fn, restore_fn = (callbacks.get('opener'), callbacks.get('restore_anchor'))
		steps: list[tuple[str, Callable[[], tuple[str, object]]]] = []
		if anchor_tid and bg and None is not broker_fn:
			steps.append(('m2a_extension_background_tab', broker_fn))
		direct_step = direct_fn if None is not direct_fn else (lambda: (cls.create_direct_window(mux, url, background=bg, verified_ctx=verified_ctx), None))
		steps.append((cls.TARGET_MODE, direct_step))
		if verified_ctx and allow_opener and in_default and None is not opener_fn:
			steps.append(('default_opener_tab', lambda: cls.__run_opener(opener_fn, restore_fn)))
		return steps
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`DedicatedWindowTargetCreator.create_isolated_target()`
	@staticmethod
	def __raise_chain_error(profile_ctx: Mapping[str, Any], err: Exception) -> None:
		if not profile_ctx.get('verified_ctx'):
			raise err
		if not bool(profile_ctx.get('allow_opener', True)):
			raise PermissionError('Cannot create tab in target profile while another Chrome profile is focused without M-2A anchor extension in Default') from err
		if not bool(profile_ctx.get('in_default')) and (not profile_ctx.get('anchor_tid')):
			raise PermissionError('Target profile cannot create a tab while another Chrome profile window is focused without an M-2A anchor extension in the target profile') from err
		raise err
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`DedicatedWindowTargetCreator.__build_chain()`
	@staticmethod
	def __run_opener(opener_fn: Callable[[], tuple[str, object]], restore_fn: Callable[[], None] | None) -> tuple[str, object]:
		if None is not restore_fn:
			restore_fn()
		return opener_fn()
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`DedicatedWindowTargetCreator.__build_chain()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	@classmethod
	def create_direct_window(cls, mux: Any, url: str, *, background: bool=True, verified_ctx: str | None=None) -> str:
		params = cls.create_target_params(url, background=background, verified_ctx=verified_ctx)
		res = mux.send('Target.createTarget', params)
		tid = res.get('targetId') if isinstance(res, dict) else None
		if not isinstance(tid, str) or (not tid):
			raise RuntimeError('Browser did not return a created dedicated window target ID')
		return tid
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_auth_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_target_id()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__create_temp_tab()`
	# @used-by tests/81–100/88.py::T88::t12
	# @used-by tests/81–100/88.py::T88::t9
	@classmethod
	def create_isolated_target(cls, mux: Any, url: str, profile_ctx: Mapping[str, Any], *, callbacks: Mapping[str, Any] | None=None) -> tuple[str, object, str]:
		r: tuple[str, object, str] | None = None
		last_err: Exception | None = None
		for mode, step_fn in cls.__build_chain(mux, url, profile_ctx, callbacks or {}):
			try:
				tid, ext_id = step_fn()
				if not isinstance(tid, str) or (not tid):
					raise RuntimeError('Browser did not return a created dedicated window target ID')
				r = (tid, ext_id, mode)
				break
			except (OSError, PermissionError, RuntimeError) as exc:
				last_err = exc
		if None is r:
			cls.__raise_chain_error(profile_ctx, last_err or RuntimeError('Failed to create isolated target'))
		return r
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`DedicatedWindowTargetCreator.create_direct_window()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_params()`
	# @used-by tests/81–100/88.py::T88::t4
	@staticmethod
	def create_target_params(url: str, *, background: bool=True, verified_ctx: str | None=None) -> dict[str, Any]:
		r: dict[str, Any] = {'newWindow': True, 'url': url}
		if background:
			r['background'] = True
		if verified_ctx:
			r['browserContextId'] = verified_ctx
		return r
	# 2026-12-27
	# "Isolate CDP agent targets in dedicated Chrome windows":
	# https://github.com/dmitry-ai/harness/issues/1103
	# @used-by :meth:`Df.Harness.Text.Browser.OpenerTabCreator.OpenerTabCreator.__open()`
	@classmethod
	def opener_window_features(cls) -> str:
		return cls.OPENER_WINDOW_FEATURES