# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
import time
from Df.Harness.Research.ChallengeClassifier import ChallengeClassifier
from Df.Harness.lib.browser import DOM_CAPTURE_EXPR
# 2026-12-10 "Defer DomPoller settle readiness while SPA loader classes are present": https://github.com/dmitry-ai/harness/issues/676
_BUSY_ATTR_RE = re.compile(r'\baria-busy\s*=\s*["\']true["\']|\bclass\s*=\s*(?:"[^"]*\b(?:loader|loading-block|fa-spin)\b[^"]*"|\'[^\']*\b(?:loader|loading-block|fa-spin)\b[^\']*\')', re.IGNORECASE)
_SCRIPT_STYLE_RE = re.compile(r'(?is)<(?:script|style)\b[^>]*>.*?</(?:script|style)>')
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class DomPoller:
	# @used-by :func:`agent_tools.text_browser._poll_dom_on_session()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__poll_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_cdp_session_headless_shell_and_dom_poller()`
	# @used-by :meth:`test_dom_poller_settle.DomPollerSettleTests.__poll()`
	# @used-by :meth:`test_dom_poller_settle.DomPollerSettleTests.test_05_settle_requires_complete_not_interactive_and_ignores_html_churn()`
	def __init__(self, cdp_sess, session_id, timeout, *, single_pass=False, settle=0.0):
		self.__sess = cdp_sess
		self.__sid = session_id
		self.__timeout = timeout
		self.__single = single_pass
		self.__settle = settle
	# 2026-12-10 "Settle SPA content before DomPoller returns authenticated captures": https://github.com/dmitry-ai/harness/issues/673
	# @used-by :meth:`DomPoller.__step()`
	def __advance(self, val: dict, state: dict) -> bool:
		done, state['seen'], immediate = self.__is_settled(val, state['seen'])
		cur = (done, val.get('textLen'))
		state['since'] = state['since'] if cur == state['marker'] else time.time()
		state['marker'] = cur
		return done and (immediate or self.__settle <= time.time() - state['since'])
	# @used-by :meth:`DomPoller.__advance()`
	def __is_settled(self, val: dict, challenge_seen_at: float | None) -> tuple[bool, float | None, bool]:
		html_str, cur_url = (val['html'], val.get('url') or '')
		ready_states = ('complete',) if 0 < self.__settle else ('complete', 'interactive')
		ready = val.get('readyState') in ready_states and cur_url not in ('', 'about:blank') and (not cur_url.startswith('about:blank#'))
		has_text = 0 < (val.get('textLen') or 0) if 0 < self.__settle else (0 < (val.get('textLen') or 0) or bool(re.sub('(?is)<(?:script|style|head|title)[^>]*>.*?</(?:script|style|head|title)>|<[^>]+>', '', html_str).strip()))
		# 2026-12-10 "Defer DomPoller settle readiness while SPA loader classes are present": https://github.com/dmitry-ai/harness/issues/676
		busy = 0 < self.__settle and bool(_BUSY_ATTR_RE.search(_SCRIPT_STYLE_RE.sub('', html_str)))
		is_challenge = ChallengeClassifier(html_str).is_challenge()
		if self.__single or (ready and has_text and (not busy) and (not is_challenge)):
			r = (True, challenge_seen_at, self.__single)
		elif is_challenge and 'complete' == val.get('readyState'):
			seen = time.time() if None is challenge_seen_at else challenge_seen_at
			r = (1.5 <= time.time() - seen, seen, True)
		else:
			r = (False, challenge_seen_at, False)
		return r
	# @used-by :meth:`DomPoller.__step()`
	def __read_once(self):
		native = self.__sess.send('Runtime.evaluate', {'expression': DOM_CAPTURE_EXPR, 'throwOnSideEffect': True, 'returnByValue': True}, session_id=self.__sid)
		val = native.get('result', {}).get('value') if isinstance(native, dict) and (not native.get('exceptionDetails')) else None
		return val if isinstance(val, dict) and isinstance(val.get('html'), str) and val['html'].strip() else None
	# 2026-12-10 "Settle SPA content before DomPoller returns authenticated captures": https://github.com/dmitry-ai/harness/issues/673
	# @used-by :meth:`DomPoller.poll()`
	def __step(self, state: dict) -> bool:
		done = False
		try:
			val = self.__read_once()
			if None is not val:
				state['data'] = val
				done = self.__advance(val, state)
		except Exception:
			if self.__single:
				raise
		return done
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_wait_repo()`
	# @used-by :func:`agent_tools.text_browser._poll_dom_on_session()`
	# @used-by :func:`test_stdin_detachment._kill_tree()`
	# @used-by :meth:`Df.Harness.TestRunner.ParallelRunner.ParallelRunner.__poll_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.PytestWorkstealRunner.PytestWorkstealRunner.__wait_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.SuiteRunner.SuiteRunner.__poll_module_proc()`
	# @used-by :meth:`Df.Harness.TestRunner.WatchdogRunner.WatchdogRunner.__poll_until_exit()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpDomCollector.CdpDomCollector.__capture_via_cdp()`
	# @used-by :meth:`Df.Harness.Text.Browser.CdpSession.CdpSession.close()`
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__poll_target()`
	# @used-by :meth:`Df.Harness.Text.Browser.HeadlessDomCollector.HeadlessDomCollector.__capture_in_shell()`
	# @used-by :meth:`test_df_harness_s11_wave2b_perf_runner_cov.DfHarnessS11Wave2bPerfRunnerCovTests.test_runner_process_tree_watchdog_semaphore_and_pytest_modes()`
	# @used-by :meth:`test_df_harness_s11_wave2c_browser.DfHarnessS11Wave2CBrowserTests.test_cdp_session_headless_shell_and_dom_poller()`
	# @used-by :meth:`test_dom_poller_settle.DomPollerSettleTests.__poll()`
	# @used-by :meth:`test_dom_poller_settle.DomPollerSettleTests.test_05_settle_requires_complete_not_interactive_and_ignores_html_churn()`
	def poll(self):
		deadline, state = (time.time() + max(1.0, float(self.__timeout)), {'data': None, 'seen': None, 'marker': None, 'since': time.time()})
		while not self.__step(state) and (not self.__single) and (time.time() < deadline):
			time.sleep(0.3)
		return state['data']
