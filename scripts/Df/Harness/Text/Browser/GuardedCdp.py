# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from fnmatch import fnmatchcase
from pathlib import Path
from urllib.parse import urldefrag, urlsplit
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
from Df.Harness.Text.Browser.AnchorExtensionJunction import AnchorExtensionJunction
from Df.Harness.Text.Browser.CdpSession import CdpSession
from Df.Harness.Text.Browser.DomPoller import DomPoller
# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
from Df.Harness.Text.Browser.ExtensionAnchorResolver import ExtensionAnchorResolver
# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
from Df.Harness.Text.Browser.OpenerTabCreator import OpenerTabCreator
from Df.Harness.Text.Browser.PreflightChecker import PreflightChecker
from Df.Harness.Text.Browser.TabCreator import TabCreator
from Df.Harness.Text.Browser.TabRemover import TabRemover
# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
from Df.Harness.lib.browser import dfh_checked_ws, dfh_endpoint, dfh_endpoint_lock, dfh_http_json, dfh_operation, dfh_query_target_infos, dfh_save_cdp_identity, dfh_session, dfh_transport, dfh_validate_profile_selector_args
from agent_tools.runtime import settings
import time
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class GuardedCdp:
	__AUTH_SETTLE = 1.5
	# @used-by :func:`test_text_browser.dom_fixture()`
	# @used-by :meth:`Df.Harness.Research.DomCapturer.DomCapturer.__resolve_guard()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.authenticated_batch()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.collect()`
	# @used-by :meth:`Df.Harness.Upwork.JobExtractor.JobExtractor.extract()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_05_guarded_capture_restores_the_stable_path_when_m2a_is_absent()`
	# @used-by :meth:`test_authenticated_batch_capture.AuthenticatedBatchCaptureTests.test_04_navigate_tab_waits_for_about_blank_before_next_url()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_preflight_guarded_cdp_tab_broker_and_collectors()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_browser.DfHarnessS11Wave2CCovBrowserTests.test_guarded_cdp_create_select_call_and_tab_broker()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_research.DfHarnessS11Wave2CCovResearchTests.test_dom_capturer_and_network_link_checker_fetch()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cross_wave.DfHarnessS11Wave2CCrossWaveTests.test_link_audit_accepts_wave2c_call_sites_and_guarded_cdp_class_seam()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_05_allow_target_mutation_boundaries_and_ownership_drift_precedence()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_07_allow_secondary_profile_inventory_and_m2a_isolation()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_02_dom_capturer_profile_validation_and_provenance_invariance()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_05_source_evaluator_and_experiment_schema_profile_provenance()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_06_cli_facades_and_domain_ops_profile_forwarding()`
	# @used-by :meth:`test_multiprofile_harness_anchor.MultiProfileHarnessAnchorTests.test_02_guarded_cdp_uses_secondary_profile_own_m2a_broker_for_capture_and_create()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.__guard()`
	# @used-by :meth:`test_secondary_profile_read.SecondaryProfileReadTests.__guard()`
	# @used-by :meth:`test_tab_chain_completion.TabChainCompletionTests.__guard()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.guard()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_m2a_extension_manifest_key_and_multi_profile_tab_broker_isolation()`
	def __init__(self, root, spec, *, config=None, http_get=None, cdp_call=None):
		if None is root or not str(root).strip():
			raise ValueError('An explicit project root is required')
		self.root = Path(root).resolve()
		if not self.root.is_dir():
			raise ValueError('Project root is not a directory')
		# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
		dfh_validate_profile_selector_args(chrome_profile=spec.get('chrome_profile'), profile_directory=spec.get('profile_directory'), browser_context_id=spec.get('browser_context_id'), allow_secondary_profile=spec.get('allow_secondary_profile'), allow_target_mutation=spec.get('allow_target_mutation'))
		self.config = settings() if None is config else deepcopy(config)
		self.spec = deepcopy(spec)
		self.session = dfh_session(spec, self.config)
		self.get = http_get or dfh_http_json
		self.__cdp_override = cdp_call
		self.call_native = dfh_transport(self.config, cdp_call)
		self.__owned = {}
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	def __batch_capture(self, mux, report: dict, url: str, tab: dict, timeout: float) -> dict:
		self.__validate_auth_url(url)
		single_pass = None is not self.__cdp_override
		try:
			if tab:
				self.__navigate_tab(mux, tab['id'], url)
			else:
				tab['id'], tab['ext'], tab['mode'] = self.__create_auth_target(mux, report, url)
			self.__verify_created_auth_context(mux, report['endpoint'], tab['id'], (report.get('target_profile') or {}).get('browser_context_id'))
			data = self.__poll_target(mux, tab['id'], report['endpoint'], timeout, single_pass)
			r = self.__capture_record(report, url, (tab['id'], tab['mode']), data, False)
		except (OSError, ValueError, RuntimeError):
			if tab:
				# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
				anchor_tid = ExtensionAnchorResolver.target_anchor(report)
				self.__broker_remove_tab(mux, anchor_tid, tab['ext'] if anchor_tid else None, tab['id'])
				tab.clear()
			raise
		return r
	# @used-by :meth:`GuardedCdp.create_tab_chain()`
	# @used-by :mod:`Df.Harness.Text.Browser.GuardedCdp`
	def __broker_create_tab(self, cdp_sess, anchor_target_id, verified_ctx, url, endpoint):
		return TabCreator(cdp_sess, self.get, anchor_target_id, verified_ctx, url, endpoint).create()
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	# @used-by :mod:`Df.Harness.Text.Browser.GuardedCdp`
	def __broker_remove_tab(self, cdp_sess, anchor_target_id, ext_tab_id, target_id):
		return TabRemover(cdp_sess, anchor_target_id, ext_tab_id, target_id).remove()
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __capture_record(self, report: dict, url: str, target: tuple, data, closed: bool) -> dict:
		target_id, target_mode = target
		browser_ws, endpoint = (report['browser']['websocket_url'], report['endpoint'])
		if not isinstance(data, dict) or not isinstance(data.get('html'), str) or (not data['html'].strip()):
			raise RuntimeError('Authenticated CDP DOM capture returned empty or invalid HTML')
		id_ref, id_hash = dfh_save_cdp_identity(self.root, {'schema_version': 1, 'observed_at': datetime.now(timezone.utc).isoformat(timespec='microseconds'), 'session_id': self.spec['session_id'], 'endpoint': endpoint, 'browser': report['browser']['product'], 'browser_websocket': browser_ws, 'target_id': target_id, 'target_mode': target_mode, 'closed_after_capture': closed, 'profile': report['profile'], 'target_profile': report.get('target_profile')})
		return {'url': data.get('url') or url, 'html': data['html'], 'title': data.get('title') or '', 'target_id': target_id, 'target_mode': target_mode, 'closed_after_capture': closed, 'cdp_identity': id_ref, 'cdp_identity_sha256': id_hash, 'endpoint': endpoint, 'target_profile': report.get('target_profile')}
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	# @used-by :meth:`GuardedCdp.call()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`GuardedCdp.create_target()`
	# @used-by :meth:`GuardedCdp.inspect()`
	def __check(self, *, require_target=True, cdp_session=None):
		override = None if self.call_native is dfh_transport(self.config, self.__cdp_override) and None is self.__cdp_override else self.call_native
		report = PreflightChecker(self.spec, config=self.config, http_get=self.get, cdp_call=override, require_target=require_target, cdp_session=cdp_session).check()
		if not report['valid']:
			raise PermissionError('; '.join(report['issues']) or 'CDP profile/target is unknown')
		return report
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __create_auth_target(self, mux, report: dict, url: str) -> tuple[str, object, str]:
		eff_ctx = (report.get('target_profile') or {}).get('browser_context_id')
		create_params = {'url': url, 'background': True, 'hidden': True, **({'browserContextId': eff_ctx} if eff_ctx else {})}
		ext_tab_id, target_mode = (None, 'hidden_session_target')
		try:
			res = mux.send('Target.createTarget', create_params)
			target_id = res.get('targetId') if isinstance(res, dict) else None
		except RuntimeError as exc:
			if not eff_ctx:
				raise
			# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
			target_id, ext_tab_id, target_mode = self.__fallback_create_tab(mux, report, url, exc)
		if not isinstance(target_id, str) or not target_id:
			raise RuntimeError('Browser did not return a created target ID for authenticated capture')
		return (target_id, ext_tab_id, target_mode)
	# @used-by :meth:`GuardedCdp.__create_target_id()`
	def __create_params(self, url: str, background: bool, hidden: bool, verified_ctx: str | None) -> dict:
		r = {'url': url, 'background': True} if (background or hidden) else {'url': url, 'newWindow': True}
		if hidden:
			r['hidden'] = True
		if verified_ctx:
			r['browserContextId'] = verified_ctx
		return r
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.create_target()`
	def __create_target_id(self, report: dict, url: str, background: bool, hidden: bool) -> tuple[str, object]:
		tp = report.get('target_profile') or {}
		browser_ws, eff_ctx = (report['browser']['websocket_url'], tp.get('browser_context_id'))
		# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
		anchor_tid = ExtensionAnchorResolver.target_anchor(report, tp)
		ext_tab_id = None
		try:
			result = self.call_native(browser_ws, 'Target.createTarget', self.__create_params(url, background, hidden, eff_ctx))
			identifier = result.get('targetId') if isinstance(result, dict) else None
		except RuntimeError as exc:
			if not eff_ctx:
				raise
			if not background and (not hidden):
				raise PermissionError('Cannot create tab in target profile while another Chrome profile is focused without M-2A anchor extension in Default') from exc
			# 2026-12-10 "Route every authenticated tab creation through the fallback chain": https://github.com/dmitry-ai/harness/issues/669
			with CdpSession(browser_ws, self.config, cdp_call=self.__cdp_override) as mux:
				identifier, ext_tab_id, _ = self.create_tab_chain(mux, eff_ctx, False is tp.get('secondary_profile'), anchor_tid, url, report['endpoint'], exc)
		if not isinstance(identifier, str) or not identifier or identifier == report['target'].get('id'):
			raise RuntimeError('Browser did not return a distinct created target ID; no ownership is assigned')
		return (identifier, ext_tab_id)
	# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
	# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
	# @used-by :meth:`GuardedCdp.__create_auth_target()`
	def __fallback_create_tab(self, mux, report: dict, url: str, exc: RuntimeError) -> tuple[str, object, str]:
		tp = report.get('target_profile') or {}
		return self.create_tab_chain(mux, tp.get('browser_context_id'), False is tp.get('secondary_profile'), ExtensionAnchorResolver.target_anchor(report, tp), url, report['endpoint'], exc)
	# @used-by :meth:`GuardedCdp.__poll_target()`
	def __fallback_ws(self, endpoint: str, target_id: str) -> str | None:
		cur_list = self.get(endpoint + '/json/list')
		found = next((t for t in cur_list if isinstance(t, dict) and t.get('id') == target_id and t.get('webSocketDebuggerUrl')), None)
		return dfh_checked_ws(found['webSocketDebuggerUrl'], endpoint) if found else None
	# @used-by :meth:`GuardedCdp.authenticated_batch()`
	# @used-by :meth:`GuardedCdp.call()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	# @used-by :meth:`GuardedCdp.create_target()`
	# @used-by :meth:`GuardedCdp.inspect()`
	# @used-by :meth:`GuardedCdp.select_owned()`
	# @used-by :mod:`Df.Harness.Text.Browser.GuardedCdp`
	@contextmanager
	def __lock(self):
		with dfh_endpoint_lock(dfh_endpoint(self.session), self.config):
			yield
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	def __navigate_tab(self, mux, target_id: str, url: str) -> None:
		self.__permitted('navigate')
		sid = mux.attach_target(target_id)
		try:
			mux.send('Page.navigate', {'url': 'about:blank'}, session_id=sid)
			self.__wait_blank(mux, sid)
			mux.send('Page.navigate', {'url': url}, session_id=sid)
		finally:
			mux.detach_target(sid)
	# @used-by :meth:`GuardedCdp.__navigate_tab()`
	# @used-by :meth:`GuardedCdp.__validate_auth_url()`
	# @used-by :meth:`GuardedCdp.call()`
	# @used-by :meth:`GuardedCdp.create_target()`
	def __permitted(self, op: str) -> None:
		allowed = set(self.session.get('allowed_operations', []))
		if 'allowed_operations' in self.spec:
			allowed &= set(self.spec['allowed_operations'])
		if op not in allowed:
			raise PermissionError(f'CDP {op} is not authorized for this session')
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __poll_target(self, mux, target_id: str, endpoint: str, timeout: float, single_pass: bool):
		fb_ws = self.__fallback_ws(endpoint, target_id) if single_pass else None
		page_sid = mux.attach_target(target_id, fallback_ws=fb_ws)
		try:
			r = DomPoller(mux, page_sid, timeout, single_pass=single_pass, settle=GuardedCdp.__AUTH_SETTLE).poll()
		finally:
			mux.detach_target(page_sid)
		return r
	# @used-by :meth:`GuardedCdp.call()`
	def __refresh_owned(self, op: str, target: dict, owned: dict | None) -> None:
		if owned:
			if 'close' == op:
				self.__owned.pop(target['id'], None)
			else:
				after = PreflightChecker(self.spec, config=self.config, http_get=self.get, cdp_call=self.__cdp_override).check()
				if after['valid']:
					owned['url'] = after['target']['url']
	# 2026-12-10 "Route every authenticated tab creation through the fallback chain": https://github.com/dmitry-ai/harness/issues/669
	# @used-by :meth:`GuardedCdp.create_tab_chain()`
	def __restore_anchor_path(self) -> None:
		AnchorExtensionJunction.restore(self.session.get('profile'))
	# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
	# @used-by :meth:`GuardedCdp.create_tab_chain()`
	@staticmethod
	def __run_tab_chain(handlers: list) -> tuple[str, object, str]:
		r, first = (None, None)
		for mode, create in handlers:
			try:
				r = (*create(), mode)
				break
			except (OSError, PermissionError, RuntimeError) as err:
				first = first or err
		if None is r:
			raise first
		return r
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __validate_auth_url(self, url: str) -> None:
		if 'browser' != self.session['surface']:
			raise PermissionError('Authenticated DOM capture requires a browser session surface')
		for op in ('create', 'read', 'close'):
			self.__permitted(op)
		parsed_req = urlsplit(urldefrag(url)[0])
		if parsed_req.scheme not in ('http', 'https') or not parsed_req.hostname:
			raise ValueError('A valid HTTP(S) URL is required for CDP DOM collection')
		if not any((fnmatchcase(url, pattern) for pattern in self.session.get('target_url_patterns', []))):
			raise PermissionError('Target URL is outside the authorized session patterns')
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.call()`
	def __validate_call(self, method: str, params: dict, op: str, target: dict, browser: dict, owned: dict | None, target_profile: dict) -> None:
		if op in ('navigate', 'write', 'close'):
			self.__validate_mutation(target, browser, owned, target_profile)
		if 'targetId' in params and params['targetId'] != target['id']:
			raise PermissionError('CDP targetId differs from the verified selection')
		if any((key in params for key in ('sessionId', 'browserContextId'))):
			raise PermissionError('Caller-supplied CDP context/session routing is unsupported')
		if 'navigate' == op and 'Page.navigate' == method and (not any((fnmatchcase(params.get('url', ''), p) for p in self.session['target_url_patterns']))):
			raise PermissionError('Navigation URL is outside the authorized session')
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.__validate_call()`
	def __validate_mutation(self, target: dict, browser: dict, owned: dict | None, target_profile: dict) -> None:
		if 'browser' != self.session['surface']:
			raise PermissionError('Existing user/app targets permit only authorized reads and screenshots')
		if owned:
			if owned['browser'] != browser['websocket_url'] or owned['url'] != target['url']:
				raise PermissionError('Owned target changed outside this guard; inspect ownership again')
		else:
			tp_ctx, t_ctx = (target_profile.get('browser_context_id'), target.get('browser_context_id'))
			ctx_bad = (None is not tp_ctx or None is not t_ctx) and t_ctx != tp_ctx
			sec_bad = True is target.get('secondary_profile') and True is not target_profile.get('secondary_profile')
			if True is not self.spec.get('allow_target_mutation') or target['id'] != self.spec.get('target_id') or ctx_bad or sec_bad:
				raise PermissionError('Existing user/app targets permit only authorized reads and screenshots')
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`GuardedCdp.__batch_capture()`
	# @used-by :meth:`GuardedCdp.capture_authenticated_dom()`
	def __verify_created_auth_context(self, mux, endpoint: str, target_id: str, effective_ctx: str | None) -> None:
		if effective_ctx:
			infos = dfh_query_target_infos(mux, self.get(endpoint + '/json/list'))
			t_info = next((ti for ti in infos if (ti.get('targetId') or ti.get('id')) == target_id), None)
			if None is t_info or t_info.get('browserContextId') != effective_ctx:
				raise PermissionError(f'Created authenticated target landed outside expected browserContextId {effective_ctx}')
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`GuardedCdp.__navigate_tab()`
	def __wait_blank(self, mux, sid: str) -> None:
		deadline, blank = (time.time() + 2.0, False)
		while not blank and time.time() < deadline:
			try:
				res = mux.send('Runtime.evaluate', {'expression': 'location.href', 'returnByValue': True}, session_id=sid)
				val = (res.get('result') or {}).get('value') if isinstance(res, dict) and (not res.get('exceptionDetails')) else None
				blank = 'about:blank' == (val.get('url') if isinstance(val, dict) else val)
			except RuntimeError:
				blank = False
			if not blank:
				time.sleep(0.01)
		if not blank:
			raise RuntimeError('Authenticated batch tab did not reset to about:blank before navigation')
	# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.authenticated_batch()`
	# @used-by :meth:`test_authenticated_batch_capture.AuthenticatedBatchCaptureTests.test_04_navigate_tab_waits_for_about_blank_before_next_url()`
	@contextmanager
	def authenticated_batch(self, *, timeout=15):
		with self.__lock():
			report, tab = (self.__check(require_target=False), {})
			# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
			anchor_tid = ExtensionAnchorResolver.target_anchor(report)
			with CdpSession(report['browser']['websocket_url'], self.config, cdp_call=self.__cdp_override) as mux:
				try:
					yield (lambda url: self.__batch_capture(mux, report, url, tab, timeout))
				finally:
					if tab:
						self.__broker_remove_tab(mux, anchor_tid, tab['ext'] if anchor_tid else None, tab['id'])
	# @used-by :meth:`Df.Harness.Research.DomCapturer.DomCapturer.__read_dom()`
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_browser.DfHarnessS11Wave2CCovBrowserTests.test_guarded_cdp_create_select_call_and_tab_broker()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_05_allow_target_mutation_boundaries_and_ownership_drift_precedence()`
	# @used-by :meth:`test_secondary_profile_read.SecondaryProfileReadTests.test_explicitly_selected_secondary_profile_tab_is_readable()`
	# @used-by :meth:`test_secondary_profile_read.SecondaryProfileReadTests.test_secondary_profile_tab_rejects_mutation()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_actual_profile_mismatch_rejected_before_content_read()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_browser_window_read_is_bound_to_the_exact_target_and_cookies_are_unsupported()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_javascript_read_requires_v8_side_effect_guard()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_m2a_extension_manifest_key_and_multi_profile_tab_broker_isolation()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_only_real_created_target_can_be_mutated_and_ownership_change_stops_close()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_port_and_caller_profile_do_not_prove_identity()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_preflight_is_repeated_and_cannot_use_stale_target()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_target_routing_and_application_shutdown_are_denied()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_user_target_read_and_screenshot_work_but_mutation_does_not()`
	def call(self, method, params=None, *, include_identity=False):
		params = deepcopy(params or {})
		op = dfh_operation(method, params)
		if 'forbidden' == op:
			raise PermissionError(f'Unsupported or unsafe CDP method: {method}')
		self.__permitted(op)
		with self.__lock():
			report = self.__check()
			target, browser = (report['target'], report['browser'])
			owned = self.__owned.get(target['id'])
			self.__validate_call(method, params, op, target, browser, owned, report.get('target_profile') or {})
			endpoint = browser['websocket_url'] if method.startswith(('Target.', 'Browser.')) else target['websocket_url']
			if method in ('Target.closeTarget', 'Browser.getWindowForTarget'):
				params['targetId'] = target['id']
			result = self.call_native(endpoint, method, params)
			self.__refresh_owned(op, target, owned)
			r = (result, deepcopy(report)) if include_identity else result
		return r
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.collect()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_05_guarded_capture_restores_the_stable_path_when_m2a_is_absent()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_07_allow_secondary_profile_inventory_and_m2a_isolation()`
	# @used-by :meth:`test_multiprofile_harness_anchor.MultiProfileHarnessAnchorTests.test_02_guarded_cdp_uses_secondary_profile_own_m2a_broker_for_capture_and_create()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_01_default_capture_uses_opener_tab_when_focus_refuses_and_m2a_is_absent()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_02_default_without_http_tab_fails_closed()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_03_failing_m2a_broker_falls_through_to_the_opener_tab()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_04_uncorrelated_opened_tabs_are_closed_before_failing()`
	# @used-by :meth:`test_opener_tab_creation.OpenerTabCreationTests.test_05_secondary_profile_never_uses_opener_tab()`
	def capture_authenticated_dom(self, url, *, timeout=15):
		self.__validate_auth_url(url)
		with self.__lock():
			report = self.__check(require_target=False)
			tp = report.get('target_profile') or {}
			# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
			eff_ctx, anchor_tid = (tp.get('browser_context_id'), ExtensionAnchorResolver.target_anchor(report, tp))
			browser_ws, endpoint, single_pass = (report['browser']['websocket_url'], report['endpoint'], None is not self.__cdp_override)
			with CdpSession(browser_ws, self.config, cdp_call=self.__cdp_override) as mux:
				target_id, ext_tab_id, target_mode = self.__create_auth_target(mux, report, url)
				try:
					self.__verify_created_auth_context(mux, endpoint, target_id, eff_ctx)
					data = self.__poll_target(mux, target_id, endpoint, timeout, single_pass)
				finally:
					closed = self.__broker_remove_tab(mux, anchor_tid, ext_tab_id if anchor_tid else None, target_id)
			# 2026-12-10 "Reuse one tab and session across authenticated batch captures": https://github.com/dmitry-ai/harness/issues/674
			r = self.__capture_record(report, url, (target_id, target_mode), data, closed)
		return r
	# 2026-12-10 "Route every authenticated tab creation through the fallback chain": https://github.com/dmitry-ai/harness/issues/669
	# 2026-12-24 "Resolve per-profile Harness extension anchors and enable secondary-profile M-2A tab brokering": https://github.com/dmitry-ai/harness/issues/894
	# @used-by :meth:`GuardedCdp.__create_target_id()`
	# @used-by :meth:`GuardedCdp.__fallback_create_tab()`
	def create_tab_chain(self, mux, verified_ctx, in_default: bool, anchor_tid, url: str, endpoint: str, exc: RuntimeError) -> tuple[str, object, str]:
		if not in_default and not anchor_tid:
			raise PermissionError('Target profile cannot create a tab while another Chrome profile window is focused without an M-2A anchor extension in the target profile') from exc
		handlers = [('default_opener_tab', lambda: OpenerTabCreator(mux, self.get, verified_ctx, url, endpoint).create())] if in_default else []
		if in_default:
			self.__restore_anchor_path()
		if anchor_tid:
			handlers.insert(0, ('m2a_extension_background_tab', lambda: self.__broker_create_tab(mux, anchor_tid, verified_ctx, url, endpoint)))
		return self.__run_tab_chain(handlers)
	# 2026-12-05 "Implement read-only access to secondary-profile tabs with Default-only creation": https://github.com/dmitry-ai/harness/issues/539
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_browser.DfHarnessS11Wave2CCovBrowserTests.test_guarded_cdp_create_select_call_and_tab_broker()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_05_allow_target_mutation_boundaries_and_ownership_drift_precedence()`
	# @used-by :meth:`test_multiprofile_harness_anchor.MultiProfileHarnessAnchorTests.test_02_guarded_cdp_uses_secondary_profile_own_m2a_broker_for_capture_and_create()`
	# @used-by :meth:`test_secondary_profile_read.SecondaryProfileReadTests.test_created_target_landing_in_secondary_profile_is_refused()`
	# @used-by :meth:`test_tab_chain_completion.TabChainCompletionTests.test_01_create_target_falls_back_to_the_opener_tab_without_m2a()`
	# @used-by :meth:`test_tab_chain_completion.TabChainCompletionTests.test_02_a_new_window_request_is_still_refused()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_dynamic_antigravity_port_read_each_time_without_launch()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_only_real_created_target_can_be_mutated_and_ownership_change_stops_close()`
	def create_target(self, url, *, background=False, hidden=False):
		if 'browser' != self.session['surface']:
			raise PermissionError('Desktop application window creation is unsupported')
		self.__permitted('create')
		if not any((fnmatchcase(url, pattern) for pattern in self.session.get('target_url_patterns', []))):
			raise PermissionError('New target URL is outside the authorized session')
		with self.__lock():
			report = self.__check(require_target=bool(self.spec.get('target_id')))
			browser_ws, eff_ctx = (report['browser']['websocket_url'], (report.get('target_profile') or {}).get('browser_context_id'))
			identifier, ext_tab_id = self.__create_target_id(report, url, background, hidden)
			created = PreflightChecker({**self.spec, 'target_id': identifier, 'target_url': url}, config=self.config, http_get=self.get, cdp_call=self.__cdp_override).check()
			ctx_mismatch = bool(eff_ctx) and created['target'].get('browser_context_id') != eff_ctx
			if not created['valid'] or created['browser']['websocket_url'] != browser_ws or ctx_mismatch:
				raise RuntimeError('Created target could not be verified in the same browser; it was left open without ownership')
			self.__owned[identifier] = {'browser': browser_ws, 'url': url, 'ext_tab_id': ext_tab_id}
			r = {'target_id': identifier, 'owner': 'this-guard', 'session_id': self.spec['session_id'], 'new_window': not (background or hidden), 'background': bool(background or hidden), 'browser': browser_ws, 'target_profile': report.get('target_profile')}
		return r
	# @used-by :meth:`Df.Harness.Research.DomCapturer.DomCapturer.capture()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_preflight_guarded_cdp_tab_broker_and_collectors()`
	# @used-by :meth:`test_secondary_profile_read.SecondaryProfileReadTests.test_explicitly_selected_secondary_profile_tab_is_readable()`
	def inspect(self, *, require_target=True):
		with self.__lock():
			r = self.__check(require_target=require_target)
		return r
	# @used-by :meth:`test_df_harness_s11_wave2c_cov_browser.DfHarnessS11Wave2CCovBrowserTests.test_guarded_cdp_create_select_call_and_tab_broker()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_04_guarded_cdp_secondary_create_capture_and_post_creation_mismatch_close()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_05_allow_target_mutation_boundaries_and_ownership_drift_precedence()`
	# @used-by :meth:`test_text_browser.TextBrowserTests.test_only_real_created_target_can_be_mutated_and_ownership_change_stops_close()`
	def select_owned(self, identifier):
		with self.__lock():
			if identifier not in self.__owned:
				raise PermissionError('Target was not created by this guard')
			self.spec['target_id'] = identifier
			self.spec.pop('target_url', None)
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
GuardedCdp._broker_create_tab = GuardedCdp._GuardedCdp__broker_create_tab
GuardedCdp._broker_remove_tab = GuardedCdp._GuardedCdp__broker_remove_tab
GuardedCdp._lock = GuardedCdp._GuardedCdp__lock
