# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Research.Collector import Collector
from Df.Harness.Research.Extractor import Extractor
from Df.Harness.Research.Response import Response
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
from Df.Harness.lib.browser import dfh_validate_profile_selector_args
from Df.Harness.lib.research import PROFILES
from agent_tools.runtime import settings
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_BASE_KEYS = ('url', 'final_url', 'cached', 'observation', 'status', 'kind', 'collector', 'content_type', 'observed_at', 'error', 'error_kind', 'dns_resolved')
# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
_CDP_KEYS = ('cdp_identity', 'cdp_identity_sha256', 'target_id', 'target_mode', 'closed_after_capture', 'endpoint', 'target_profile')
_OPT_KEYS = ('cdp_identity', 'cdp_identity_sha256', 'target_profile')
class BrowserCollector:
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :func:`agent_tools.research.collect_browser()`
	# @used-by :meth:`Df.Harness.Research.BatchCollector.BatchCollector.__run_browser_url()`
	# @used-by :meth:`Df.Harness.Research.HttpCollector.HttpCollector.__collect_single()`
	# @used-by :meth:`Df.Harness.Research.HttpCollector.HttpCollector.__run_browser_fallback()`
	# @used-by :meth:`test_df_harness_s11_wave2c_research.DfHarnessS11Wave2CResearchTests.test_batch_http_and_browser_collectors_and_site_summarizer()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_01_cdp_dom_and_browser_collector_profile_isolation_and_scope()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_06_default_opener_tab_passes_source_evaluator_and_rejects_secondary_profile()`
	def __init__(self, root, url, *, profile: str='html', scope: str='public', session_id=None, chrome_profile=None, browser_context_id=None, refresh_reason=None, max_age: float=86400, cdp_port=None, timeout: float=15, context=None, config=None, http_get=None, cdp_call=None, cdp_fetcher=None, headless_shell=None) -> None:
		self.__root = root
		self.__url = url
		self.__profile = profile
		self.__scope = scope
		self.__session_id = session_id
		self.__chrome_profile = chrome_profile
		self.__browser_context_id = browser_context_id
		self.__refresh_reason = refresh_reason
		self.__max_age = max_age
		self.__cdp_port = cdp_port
		self.__timeout = timeout
		self.__context = context
		self.__config = config
		self.__http_get = http_get
		self.__cdp_call = cdp_call
		self.__cdp_fetcher = cdp_fetcher
		self.__headless_shell = headless_shell
	# @used-by :meth:`BrowserCollector.__collect_single()`
	def __build_item(self, observation: dict, cdp_meta: dict, eff_profile: str) -> dict:
		item = {k: observation.get(k) for k in (*_BASE_KEYS, *_OPT_KEYS) if None is not observation.get(k) or k in _BASE_KEYS}
		for key in _CDP_KEYS:
			if key in cdp_meta:
				item[key] = cdp_meta[key]
		if not observation.get('error'):
			try:
				item.update(Extractor.extract_observation(self.__root, observation['observation'], eff_profile))
			except (OSError, ValueError, KeyError, TypeError, LookupError) as exc:
				item['extraction_error'] = type(exc).__name__
				item['detail'] = 'DOM observation saved; inspect the source or choose another extraction profile'
		return item
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`BrowserCollector.collect()`
	def __collect_single(self, url: str) -> dict:
		eff_profile = 'document' if 'auto' == self.__profile else self.__profile
		if eff_profile not in PROFILES:
			raise ValueError(f'Unknown extraction profile: {self.__profile}')
		norm_cp, norm_bctx, eff_sid, eff_scope, obs_ctx = self.__resolve_profile_context()
		cdp_meta: dict = {}
		obs = Collector(self.__root, url, scope=eff_scope, max_age=self.__max_age, refresh_reason=self.__refresh_reason, timeout=self.__timeout, fetcher=lambda target, _h, ft: self.__read_dom(target, ft, cdp_meta, eff_sid, norm_cp, norm_bctx), observation_kind='dom', context=obs_ctx, extra_meta=cdp_meta).collect()
		return self.__build_item(obs, cdp_meta, eff_profile)
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`BrowserCollector.__collect_single()`
	def __read_dom(self, target: str, fetch_timeout: float, cdp_meta: dict, eff_sid: str | None, norm_cp: str | None, norm_bctx: str | None) -> Response:
		extra = {**({'chrome_profile': norm_cp} if norm_cp else {}), **({'browser_context_id': norm_bctx} if norm_bctx else {})}
		if None is not self.__cdp_fetcher:
			capture = self.__cdp_fetcher(self.__root, target, cdp_port=self.__cdp_port, timeout=fetch_timeout, config=self.__config, http_get=self.__http_get, cdp_call=self.__cdp_call, **extra)
		else:
			from Df.Harness.Text.Browser.CdpDomCollector import CdpDomCollector
			from Df.Harness.lib.browser import dfh_browser_seam
			fn = dfh_browser_seam('collect_cdp_dom', lambda r, t, **kw: CdpDomCollector(r, t, **kw).collect())
			capture = fn(self.__root, target, cdp_port=self.__cdp_port, session_id=eff_sid, timeout=fetch_timeout, config=self.__config, http_get=self.__http_get, cdp_call=self.__cdp_call, headless_shell=self.__headless_shell, **extra)
		if not isinstance(capture, dict) or not isinstance(capture.get('html'), str):
			raise ValueError('CDP DOM capture did not return HTML payload')
		cdp_meta.update(capture)
		return Response(capture.get('url') or target, 0, 'text/html', capture['html'].encode('utf-8'))
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`BrowserCollector.__collect_single()`
	# @used-by :meth:`BrowserCollector.collect()`
	def __resolve_profile_context(self) -> tuple[str | None, str | None, str | None, str, dict | None]:
		sel = dfh_validate_profile_selector_args(chrome_profile=self.__chrome_profile, browser_context_id=self.__browser_context_id, context=self.__context)
		norm_cp, norm_bctx = (sel['chrome_profile'], sel['browser_context_id'])
		eff_sid = self.__resolve_session_id(bool(norm_cp or norm_bctx))
		obs_ctx = {**dict(self.__context or {}), **({'chrome_profile': norm_cp} if norm_cp else {}), **({'browser_context_id': norm_bctx} if norm_bctx else {})}
		if eff_sid:
			obs_ctx.setdefault('session_id', eff_sid)
		return (norm_cp, norm_bctx, eff_sid, self.__resolve_scope(eff_sid, norm_cp, norm_bctx), obs_ctx or None)
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`BrowserCollector.__resolve_profile_context()`
	def __resolve_scope(self, eff_sid: str | None, norm_cp: str | None, norm_bctx: str | None) -> str:
		non_def = (None is not norm_cp and 'Default' != norm_cp) or None is not norm_bctx
		tok = norm_cp or norm_bctx
		if 'public' != self.__scope:
			r = self.__scope
		elif non_def:
			r = f'CDP-session:{eff_sid}:profile:{tok}' if eff_sid else f'CDP-profile:{tok}'
		elif eff_sid:
			r = f'CDP-session:{eff_sid}'
		else:
			r = self.__scope
		return r
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :meth:`BrowserCollector.__resolve_profile_context()`
	def __resolve_session_id(self, has_prof: bool) -> str | None:
		eff_sid = self.__session_id.strip() if isinstance(self.__session_id, str) and self.__session_id.strip() else None
		if None is eff_sid and has_prof:
			cfg = settings() if None is self.__config else self.__config
			raw_prim = cfg.get('text', {}).get('browser', {}).get('primary_session_id') if isinstance(cfg, dict) else None
			eff_sid = raw_prim.strip() if isinstance(raw_prim, str) and raw_prim.strip() else None
		if has_prof and None is eff_sid and None is self.__cdp_fetcher:
			raise PermissionError('Explicit Chrome profile browser collection requires an authorized session_id or primary_session_id')
		return eff_sid
	# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
	# @used-by :func:`agent_tools.research.collect_browser()`
	# @used-by :meth:`Df.Harness.Research.BatchCollector.BatchCollector.__run_browser_url()`
	# @used-by :meth:`Df.Harness.Research.HttpCollector.HttpCollector.__collect_single()`
	# @used-by :meth:`Df.Harness.Research.HttpCollector.HttpCollector.__run_browser_fallback()`
	# @used-by :meth:`test_df_harness_s11_wave2c_research.DfHarnessS11Wave2CResearchTests.test_batch_http_and_browser_collectors_and_site_summarizer()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_01_cdp_dom_and_browser_collector_profile_isolation_and_scope()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_06_default_opener_tab_passes_source_evaluator_and_rejects_secondary_profile()`
	def collect(self) -> dict:
		if isinstance(self.__url, (list, tuple)) and 1 != len(self.__url):
			norm_cp, norm_bctx, _, _, _ = self.__resolve_profile_context()
			from Df.Harness.Research.BatchCollector import BatchCollector
			r = BatchCollector.collect_browser_batch(self.__root, self.__url, profile=self.__profile, scope=self.__scope, session_id=self.__session_id, chrome_profile=norm_cp, browser_context_id=norm_bctx, refresh_reason=self.__refresh_reason, max_age=self.__max_age, cdp_port=self.__cdp_port, timeout=self.__timeout, context=self.__context, config=self.__config, http_get=self.__http_get, cdp_call=self.__cdp_call, cdp_fetcher=self.__cdp_fetcher)
		else:
			url = self.__url[0] if isinstance(self.__url, (list, tuple)) else self.__url
			r = self.__collect_single(url)
		return r
