# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from copy import deepcopy
import time
from urllib.parse import urlsplit
from Df.Harness.Text.Browser.CdpSession import CdpSession
# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
from Df.Harness.Text.Browser.ExtensionAnchorResolver import ExtensionAnchorResolver
from Df.Harness.Text.Browser.PreflightChecker import PreflightChecker
# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
from Df.Harness.Text.Browser.ProfileTargetResolver import ProfileTargetResolver
from Df.Harness.lib.browser import dfh_checked_ws, dfh_discover_cdp_browser, dfh_endpoint, dfh_http_json, dfh_query_target_infos, dfh_session, dfh_validate_profile_selector_args
from agent_tools.runtime import settings
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class AnchorStatusChecker:
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :func:`agent_tools.text_browser.browser_anchor_status()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__check_anchor()`
	# @used-by :meth:`test_anchor_junction_diagnostics.AnchorJunctionDiagnosticsTests.test_02_anchor_status_reports_the_restored_junction()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_preflight_guarded_cdp_tab_broker_and_collectors()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_browser.DfHarnessS11Wave2CCovBrowserTests.test_anchor_status_preflight_ext_sentinel_and_lib_helpers()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_02_non_circular_anchor_bootstrap_and_explicit_profile_resolution()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_05_allow_target_mutation_boundaries_and_ownership_drift_precedence()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_07_allow_secondary_profile_inventory_and_m2a_isolation()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.setUp()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.test_02_anchor_status_checker_binds_live_profile_anchor_and_verifies_m2a()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.test_03_bind_anchor_tab_fails_closed_when_context_lacks_harness_extension()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_05_secondary_profile_never_uses_opener_tab()`
	def __init__(self, *, session_id=None, chrome_profile=None, init_sentinel_tab=None, bind_anchor_tab=None, config=None, http_get=None, cdp_call=None):
		self.__cfg = settings() if None is config else deepcopy(config)
		self.__sid = session_id or self.__cfg.get('text', {}).get('browser', {}).get('primary_session_id') or 'chrome-default'
		self.__chrome_profile = dfh_validate_profile_selector_args(chrome_profile=chrome_profile)['chrome_profile']
		self.__init_tab = init_sentinel_tab
		self.__bind_tab = bind_anchor_tab
		self.__http_get = http_get
		self.__cdp_call = cdp_call
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`AnchorStatusChecker.check()`
	def __bind_anchor(self, session: dict, ext_id: str | None) -> bool:
		if not isinstance(ext_id, str) or not ext_id.strip():
			raise PermissionError('Session profile has no configured Harness extension_id to bind')
		endpoint = dfh_endpoint(session)
		_, targets, browser_ws = dfh_discover_cdp_browser(endpoint, self.__http_get or dfh_http_json)
		tab_id = self.__bind_tab.strip()
		with CdpSession(browser_ws, self.__cfg, cdp_call=self.__cdp_call) as mux:
			infos = dfh_query_target_infos(mux, targets)
			hit = next((ti for ti in infos if (ti.get('targetId') or ti.get('id')) == tab_id), None)
			ctx = (hit or {}).get('browserContextId')
			if not isinstance(ctx, str) or not ctx:
				raise ValueError(f'Explicit anchor target_id not found with browserContextId: {self.__bind_tab}')
			anchor_tid = self.__find_context_anchor(ext_id, infos, ctx)
			ExtensionAnchorResolver.bind_profile(mux, anchor_tid, self.__chrome_profile or 'Default')
		return True
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`AnchorStatusChecker.__bind_anchor()`
	@staticmethod
	def __find_context_anchor(ext_id: str, infos: list, ctx: str) -> str:
		pfx = f'chrome-extension://{ext_id.strip()}/'
		matches = [ti for ti in infos if ti.get('browserContextId') == ctx and str(ti.get('url') or '').startswith(pfx)]
		if not matches:
			raise PermissionError(f'Harness extension {ext_id} is not loaded in target browserContextId {ctx}')
		chosen = next((ti for ti in matches if ti.get('url') == pfx + 'offscreen.html'), matches[0])
		return str(chosen.get('targetId') or chosen.get('id'))
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`AnchorStatusChecker.check()`
	def __init_sentinel(self, session: dict, sentinel_origin: str, sentinel_cookie: str) -> bool:
		is_secondary = None is not self.__chrome_profile and 'Default' != self.__chrome_profile
		default_ctx = self.__verify_default_for_secondary() if is_secondary else None
		endpoint = dfh_endpoint(session)
		_, targets, browser_ws = dfh_discover_cdp_browser(endpoint, self.__http_get or dfh_http_json)
		tab_id = self.__init_tab.strip()
		match = next((t for t in targets if isinstance(t, dict) and 'page' == t.get('type') and t.get('id') == tab_id), None)
		if not match:
			raise ValueError(f'Explicit profile tab_id not found: {self.__init_tab}')
		fb_ws = dfh_checked_ws(match['webSocketDebuggerUrl'], endpoint) if match.get('webSocketDebuggerUrl') else None
		with CdpSession(browser_ws, self.__cfg, cdp_call=self.__cdp_call) as mux:
			if is_secondary:
				self.__require_secondary_context(mux, targets, tab_id, match, default_ctx)
			r = self.__set_sentinel_cookie(mux, tab_id, fb_ws, sentinel_origin, sentinel_cookie, is_secondary)
		return r
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`AnchorStatusChecker.__init_sentinel()`
	def __require_secondary_context(self, mux, targets: list, tab_id: str, match: dict, default_ctx: str) -> None:
		infos = dfh_query_target_infos(mux, targets)
		t_info = next((ti for ti in infos if (ti.get('targetId') or ti.get('id')) == tab_id), None)
		tab_ctx = (t_info or {}).get('browserContextId') or match.get('browserContextId')
		if not isinstance(tab_ctx, str) or not tab_ctx or tab_ctx == default_ctx:
			raise PermissionError(f'Secondary profile sentinel tab {tab_id} must belong to a distinct non-Default browserContextId')
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`AnchorStatusChecker.__init_sentinel()`
	def __set_sentinel_cookie(self, mux, tab_id: str, fb_ws: str | None, sentinel_origin: str, sentinel_cookie: str, is_secondary: bool) -> bool:
		attach_sid = mux.attach_target(tab_id, fallback_ws=fb_ws)
		val = f'profile-verified:{self.__chrome_profile}' if is_secondary else 'default-verified'
		try:
			set_res = mux.send('Network.setCookie', {'name': sentinel_cookie, 'value': val, 'url': sentinel_origin + '/', 'domain': urlsplit(sentinel_origin).hostname, 'path': '/', 'secure': True, 'httpOnly': True, 'sameSite': 'Strict', 'expires': int(time.time()) + 315360000}, session_id=attach_sid)
			r = bool(isinstance(set_res, dict) and set_res.get('success', True))
		finally:
			mux.detach_target(attach_sid)
		return r
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`AnchorStatusChecker.__init_sentinel()`
	def __verify_default_for_secondary(self) -> str:
		base = PreflightChecker({'session_id': self.__sid}, config=self.__cfg, http_get=self.__http_get, cdp_call=self.__cdp_call, require_target=False).check()
		default_ctx = base.get('profile', {}).get('browser_context_id')
		if not isinstance(default_ctx, str) or not default_ctx:
			raise PermissionError('Cannot initialize secondary profile sentinel without verified Default browser_context_id')
		return default_ctx
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :func:`agent_tools.text_browser.browser_anchor_status()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__check_anchor()`
	# @used-by :meth:`test_anchor_junction_diagnostics.AnchorJunctionDiagnosticsTests.test_02_anchor_status_reports_the_restored_junction()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_preflight_guarded_cdp_tab_broker_and_collectors()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_browser.DfHarnessS11Wave2CCovBrowserTests.test_anchor_status_preflight_ext_sentinel_and_lib_helpers()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_02_non_circular_anchor_bootstrap_and_explicit_profile_resolution()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_05_allow_target_mutation_boundaries_and_ownership_drift_precedence()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_07_allow_secondary_profile_inventory_and_m2a_isolation()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.setUp()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.test_02_anchor_status_checker_binds_live_profile_anchor_and_verifies_m2a()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.test_03_bind_anchor_tab_fails_closed_when_context_lacks_harness_extension()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_05_secondary_profile_never_uses_opener_tab()`
	def check(self) -> dict:
		session = dfh_session({'session_id': self.__sid}, self.__cfg)
		prof_cfg = session.get('profile', {})
		sentinel_origin, sentinel_cookie = ProfileTargetResolver.sentinel_coords(self.__chrome_profile, prof_cfg)
		# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
		anchor_bound = self.__bind_anchor(session, prof_cfg.get('extension_id')) if isinstance(self.__bind_tab, str) and self.__bind_tab.strip() else False
		sentinel_initialized = self.__init_sentinel(session, sentinel_origin, sentinel_cookie) if isinstance(self.__init_tab, str) and self.__init_tab.strip() else False
		spec = {'session_id': self.__sid, **({'chrome_profile': self.__chrome_profile} if self.__chrome_profile else {})}
		report = PreflightChecker(spec, config=self.__cfg, http_get=self.__http_get, cdp_call=self.__cdp_call, require_target=False).check()
		# 2026-12-10 "Restore the stable M-2A extension path from the anchor diagnostics": https://github.com/dmitry-ai/harness/issues/671
		return {'valid': report['valid'], 'session_id': self.__sid, 'extension_id': prof_cfg.get('extension_id'), 'extension_path': prof_cfg.get('extension_path'), 'sentinel_origin': sentinel_origin, 'sentinel_cookie': sentinel_cookie, 'sentinel_initialized': sentinel_initialized, 'anchor_bound': anchor_bound, 'profile': report['profile'], 'profile_anchors': report['profile'].get('profile_anchors'), 'target_profile': report.get('target_profile'), 'endpoint': report.get('endpoint'), 'issues': report['issues'], 'anchor_junction': report.get('anchor_junction')}
