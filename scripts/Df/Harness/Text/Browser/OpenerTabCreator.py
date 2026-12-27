# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import json
import uuid
# 2026-12-27
# "Isolate CDP agent targets in dedicated Chrome windows":
# https://github.com/dmitry-ai/harness/issues/1103
from Df.Harness.Text.Browser.DedicatedWindowTargetCreator import DedicatedWindowTargetCreator
from Df.Harness.Text.Browser.TabCreator import TabCreator
from Df.Harness.Text.Browser.TabRemover import TabRemover
from Df.Harness.lib.browser import dfh_query_target_infos
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
class OpenerTabCreator:
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_auth_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_target_id()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__create_temp_tab()`
	# @used-by tests/81–100/88.py::T88::t6
	def __init__(self, cdp_sess, get, verified_ctx, url, endpoint):
		self.__sess = cdp_sess
		self.__get = get
		self.__ctx = verified_ctx
		self.__endpoint = endpoint
		self.__tabs = TabCreator(cdp_sess, get, None, verified_ctx, url, endpoint)
	# 2026-12-10 "Route every authenticated tab creation through the fallback chain": https://github.com/dmitry-ai/harness/issues/669
	# @used-by :meth:`OpenerTabCreator.create()`
	def __discard(self, placeholder: str) -> None:
		try:
			infos = dfh_query_target_infos(self.__sess, self.__get(self.__endpoint + '/json/list'))
			for ti in infos:
				if ti.get('browserContextId') == self.__ctx and placeholder == ti.get('url'):
					TabRemover(self.__sess, None, None, ti.get('targetId') or ti.get('id')).remove()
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
	# @used-by tests/81–100/88.py::T88::t6
	def __open(self, opener_id: str, placeholder: str) -> None:
		sid = self.__sess.attach_target(opener_id)
		try:
			frame = self.__sess.send('Page.getFrameTree', {}, session_id=sid)
			world = self.__sess.send('Page.createIsolatedWorld', {'frameId': self.__field(frame, 'frameTree', 'frame', 'id'), 'worldName': 'harness-opener'}, session_id=sid)
			# 2026-12-27
			# "Isolate CDP agent targets in dedicated Chrome windows":
			# https://github.com/dmitry-ai/harness/issues/1103
			expression = 'void window.open(' + json.dumps(placeholder) + ", '_blank', " + json.dumps(DedicatedWindowTargetCreator.opener_window_features()) + ')'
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
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_auth_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__create_target_id()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.__create_temp_tab()`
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
