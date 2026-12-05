# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urldefrag
from Df.Harness.Research.Collector import Collector
from Df.Harness.Research.Extractor import Extractor
from Df.Harness.Research.Response import Response
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
from Df.Harness.lib.browser import dfh_validate_profile_selector_args
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class DomCapturer:
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :func:`agent_tools.research.capture_dom()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_research.DfHarnessS11Wave2CCovResearchTests.test_dom_capturer_and_network_link_checker_fetch()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_02_dom_capturer_profile_validation_and_provenance_invariance()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	def __init__(self, root, url: str, tab_id: str, *, session_id=None, chrome_profile=None, browser_context_id=None, refresh_reason=None, context=None, config=None, guard=None) -> None:
		self.__root = root
		self.__url = url
		self.__tab_id = tab_id
		self.__session_id = session_id
		self.__chrome_profile = chrome_profile
		self.__browser_context_id = browser_context_id
		self.__refresh_reason = refresh_reason
		self.__context = context
		self.__config = config
		self.__guard = guard
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`DomCapturer.capture()`
	@staticmethod
	def __observed_target_profile(identity: dict) -> dict | None:
		id_tp = identity.get('target_profile')
		t_ctx = identity['target'].get('browser_context_id')
		tp_ctx = id_tp.get('browser_context_id') if isinstance(id_tp, dict) else None
		if isinstance(t_ctx, str) and t_ctx and t_ctx != tp_ctx:
			r: dict | None = {'chrome_profile': None, 'browser_context_id': t_ctx, 'secondary_profile': identity['target'].get('secondary_profile'), 'selector_source': 'observed_target'}
		else:
			r = id_tp if isinstance(id_tp, dict) else None
		return r
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`DomCapturer.capture()`
	def __read_dom(self, guard, identity: dict, target: str) -> Response:
		from Df.Harness.lib.browser import MINIMAL_DOM_CAPTURE_EXPR
		native, actual = guard.call('Runtime.evaluate', {'expression': MINIMAL_DOM_CAPTURE_EXPR, 'throwOnSideEffect': True, 'returnByValue': True}, include_identity=True)
		drift = actual['browser']['websocket_url'] != identity['browser']['websocket_url'] or actual['profile'] != identity['profile'] or actual['account'] != identity['account'] or (actual['target']['id'] != self.__tab_id) or (actual.get('target_profile') != identity.get('target_profile')) or (actual['target'].get('browser_context_id') != identity['target'].get('browser_context_id')) or (actual['target'].get('secondary_profile') != identity['target'].get('secondary_profile'))
		if drift:
			raise ValueError('CDP identity changed during DOM capture; no content proof is issued')
		if not isinstance(native, dict) or native.get('exceptionDetails'):
			raise ValueError('Native DOM evaluation did not complete without side effects')
		data = native.get('result', {}).get('value')
		if not isinstance(data, dict) or not isinstance(data.get('html'), str) or urldefrag(data.get('url', ''))[0] != urldefrag(target)[0]:
			raise ValueError('Tab navigated or DOM capture does not match the intended resource')
		return Response(data['url'], 0, 'text/html', data['html'].encode('utf-8'))
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`DomCapturer.capture()`
	def __resolve_guard(self, sel: dict):
		from Df.Harness.Text.Browser.GuardedCdp import GuardedCdp
		if not isinstance(self.__session_id, str) or not self.__session_id or (not isinstance(self.__tab_id, str)) or (not self.__tab_id):
			raise ValueError('Explicit authorized CDP session_id and exact tab ID required')
		if None is self.__guard:
			spec = {'session_id': self.__session_id, 'target_id': self.__tab_id, **({'chrome_profile': sel['chrome_profile']} if sel['chrome_profile'] else {}), **({'browser_context_id': sel['browser_context_id']} if sel['browser_context_id'] else {})}
			guard = GuardedCdp(self.__root, spec, config=self.__config)
		elif not isinstance(self.__guard, GuardedCdp) or self.__guard.root != Path(self.__root).resolve():
			raise ValueError('DOM reader needs a GuardedCDP instance for this exact project')
		else:
			guard = self.__guard
			g_sel = dfh_validate_profile_selector_args(chrome_profile=guard.spec.get('chrome_profile'), profile_directory=guard.spec.get('profile_directory'), browser_context_id=guard.spec.get('browser_context_id'))
			if g_sel['chrome_profile'] != sel['chrome_profile'] or g_sel['browser_context_id'] != sel['browser_context_id']:
				raise ValueError('DOM guard profile selectors differ from explicit selector arguments')
		if guard.spec.get('session_id') != self.__session_id or guard.spec.get('target_id') != self.__tab_id:
			raise ValueError('DOM session/target differs from the explicitly selected guard')
		return guard
	# 2026-12-05 "Implement read-only access to secondary-profile tabs with Default-only creation": https://github.com/dmitry-ai/harness/issues/539
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :func:`agent_tools.research.capture_dom()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_research.DfHarnessS11Wave2CCovResearchTests.test_dom_capturer_and_network_link_checker_fetch()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_02_dom_capturer_profile_validation_and_provenance_invariance()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	# @uses :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.inspect()`
	def capture(self) -> dict:
		from Df.Harness.lib.browser import dfh_save_cdp_identity
		sel = dfh_validate_profile_selector_args(chrome_profile=self.__chrome_profile, browser_context_id=self.__browser_context_id, context=self.__context)
		guard = self.__resolve_guard(sel)
		identity = guard.inspect()
		if urldefrag(identity['target'].get('url', ''))[0] != urldefrag(self.__url)[0]:
			raise ValueError('Explicit tab ID must match the requested URL; no navigation or account fallback')
		obs_tp = DomCapturer.__observed_target_profile(identity)
		tp_extra = {'target_profile': obs_tp} if isinstance(obs_tp, dict) else {}
		id_ref, id_hash = dfh_save_cdp_identity(self.__root, {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(timespec='microseconds'), 'session_id': self.__session_id, 'target_id': self.__tab_id, 'browser_websocket': identity['browser']['websocket_url'], 'profile': identity['profile'], 'account': identity['account'], 'target': {key: identity['target'].get(key) for key in ('browser_context_id', 'secondary_profile')}, **tp_extra})
		obs_ctx = {**dict(self.__context or {}), **({'chrome_profile': sel['chrome_profile']} if sel['chrome_profile'] else {}), **({'browser_context_id': sel['browser_context_id']} if sel['browser_context_id'] else {})}
		obs_ctx.setdefault('session_id', self.__session_id)
		obs = Collector(self.__root, self.__url, scope=f'CDP-session:{self.__session_id}:tab:{self.__tab_id}:identity:{id_ref}', max_age=0, refresh_reason=self.__refresh_reason, fetcher=lambda target, _h, _t: self.__read_dom(guard, identity, target), observation_kind='dom', context=obs_ctx, extra_meta={'cdp_identity': id_ref, 'cdp_identity_sha256': id_hash, **tp_extra}).collect()
		extra = {} if obs['error'] else Extractor.extract_observation(self.__root, obs['observation'])
		return {**obs, **extra, 'cdp_identity': id_ref, 'cdp_identity_sha256': id_hash, **tp_extra}
