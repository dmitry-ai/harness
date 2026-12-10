# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import json
import uuid
from Df.Harness.Text.Browser.TabCreator import TabCreator
from Df.Harness.lib.browser import dfh_query_target_infos
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
class OpenerTabCreator:
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__fallback_create_tab()`
	def __init__(self, cdp_sess, get, verified_ctx, url, endpoint):
		self.__sess = cdp_sess
		self.__get = get
		self.__ctx = verified_ctx
		self.__endpoint = endpoint
		self.__tabs = TabCreator(cdp_sess, get, None, verified_ctx, url, endpoint)
	# @used-by :meth:`OpenerTabCreator.__discard()`
	def __close(self, target_id: str) -> None:
		try:
			self.__sess.send('Target.closeTarget', {'targetId': target_id})
		except Exception:
			pass
	# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
	# @used-by :meth:`OpenerTabCreator.create()`
	def __discard(self, placeholder: str) -> None:
		try:
			infos = dfh_query_target_infos(self.__sess, self.__get(self.__endpoint + '/json/list'))
			for ti in infos:
				if ti.get('browserContextId') == self.__ctx and placeholder == ti.get('url'):
					self.__close(ti.get('targetId') or ti.get('id'))
		except Exception:
			pass
	# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
	# @used-by :meth:`OpenerTabCreator.__open()`
	@staticmethod
	def __field(value, *path):
		r = value
		try:
			for key in path:
				r = r[key]
		except (KeyError, TypeError) as err:
			raise RuntimeError('Opener tab protocol response lacks ' + '.'.join(path)) from err
		return r
	# @used-by :meth:`OpenerTabCreator.create()`
	def __open(self, opener_id: str, placeholder: str) -> None:
		sid = self.__sess.attach_target(opener_id)
		try:
			frame = self.__sess.send('Page.getFrameTree', {}, session_id=sid)
			world = self.__sess.send('Page.createIsolatedWorld', {'frameId': self.__field(frame, 'frameTree', 'frame', 'id'), 'worldName': 'harness-opener'}, session_id=sid)
			expression = 'void window.open(' + json.dumps(placeholder) + ", '_blank', 'noopener')"
			self.__sess.send('Runtime.evaluate', {'expression': expression, 'contextId': self.__field(world, 'executionContextId'), 'userGesture': True, 'returnByValue': True}, session_id=sid)
		finally:
			self.__sess.detach_target(sid)
	# @used-by :meth:`OpenerTabCreator.create()`
	def __pick_opener(self) -> str:
		infos = dfh_query_target_infos(self.__sess, self.__get(self.__endpoint + '/json/list'))
		ids = [ti.get('targetId') or ti.get('id') for ti in infos if 'page' == ti.get('type') and ti.get('browserContextId') == self.__ctx and str(ti.get('url') or '').startswith(('http://', 'https://'))]
		if not ids:
			raise PermissionError('Default context has no live HTTP(S) tab to open the tab from (opener tab fallback)')
		return ids[0]
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__fallback_create_tab()`
	def create(self) -> tuple[str, None]:
		placeholder = f'about:blank#{uuid.uuid4().hex}'
		self.__open(self.__pick_opener(), placeholder)
		try:
			target_id = self.__tabs.wait_target_id(placeholder)
			self.__tabs.navigate(target_id)
		except Exception:
			self.__discard(placeholder)
			raise
		return (target_id, None)
