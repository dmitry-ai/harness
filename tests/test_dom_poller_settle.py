# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Settle SPA content before DomPoller returns authenticated captures": https://github.com/dmitry-ai/harness/issues/673
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Text.Browser.DomPoller import DomPoller
URL = 'https://portal.invalid/case/1'
SHELL = {'url': URL, 'html': '<html><body><nav>Support</nav><p>Loading</p></body></html>', 'title': 'Portal', 'readyState': 'complete', 'textLen': 18}
FULL = {'url': URL, 'html': '<html><body><nav>Support</nav><div>Message one</div><div>Message two</div></body></html>', 'title': 'Portal', 'readyState': 'complete', 'textLen': 40}
CHALLENGE = {'url': URL, 'html': '<html><head><title>Just a moment...</title></head><body><p>Checking your browser before accessing</p></body></html>', 'title': 'Just a moment...', 'readyState': 'complete', 'textLen': 40}
class DomPollerSettleTests(unittest.TestCase):
	# @used-by :meth:`DomPollerSettleTests.test_01_content_that_grows_after_the_first_ready_sample_is_returned_complete()`
	# @used-by :meth:`DomPollerSettleTests.test_02_a_static_page_returns_after_the_settle_window()`
	# @used-by :meth:`DomPollerSettleTests.test_03_zero_settle_keeps_the_first_ready_sample()`
	# @used-by :meth:`DomPollerSettleTests.test_04_a_challenge_page_is_not_delayed_by_settle()`
	# @used-by :meth:`DomPollerSettleTests.test_05_settle_requires_complete_not_interactive_and_ignores_html_churn()`
	# @used-by :meth:`DomPollerSettleTests.test_06_zero_textlen_shell_does_not_settle_when_settle_positive()`
	# @used-by :meth:`DomPollerSettleTests.test_07_settle_waits_until_spa_loader_classes_clear()`
	# @used-by :meth:`DomPollerSettleTests.test_08_settle_ignores_loader_tokens_inside_head_style_and_script()`
	def __poll(self, pages: list, **kwargs) -> tuple:
		now = [1000.0]
		clock = SimpleNamespace(time=lambda: now[0], sleep=lambda seconds: now.__setitem__(0, now[0] + seconds))
		sess = mock.Mock()
		sess.send.side_effect = lambda *_a, **_k: {'result': {'value': dict(pages[min(sess.send.call_count - 1, len(pages) - 1)])}}
		with mock.patch('Df.Harness.Text.Browser.DomPoller.time', clock):
			data = DomPoller(sess, 'sid', kwargs.pop('timeout', 60), **kwargs).poll()
		return (data, sess.send.call_count, now[0] - 1000.0)
	# @used-by :mod:`unittest`
	def test_01_content_that_grows_after_the_first_ready_sample_is_returned_complete(self) -> None:
		pages = [SHELL] * 4 + [FULL]
		data, reads, _ = self.__poll(pages, settle=2.0)
		self.assertIn('Message two', data['html'])
		self.assertLess(5, reads)
		self.assertNotIn('Message two', self.__poll(pages)[0]['html'])
	# @used-by :mod:`unittest`
	def test_02_a_static_page_returns_after_the_settle_window(self) -> None:
		data, reads, elapsed = self.__poll([FULL], settle=1.0)
		self.assertIn('Message one', data['html'])
		self.assertLessEqual(1.0, elapsed)
		self.assertLess(3, reads)
	# @used-by :mod:`unittest`
	def test_03_zero_settle_keeps_the_first_ready_sample(self) -> None:
		_, reads, elapsed = self.__poll([FULL])
		self.assertEqual(1, reads)
		self.assertEqual(0.0, elapsed)
	# @used-by :mod:`unittest`
	def test_04_a_challenge_page_is_not_delayed_by_settle(self) -> None:
		data, _, elapsed = self.__poll([CHALLENGE], settle=30.0)
		self.assertIn('Just a moment', data['html'])
		self.assertGreater(5.0, elapsed)
	# @used-by :mod:`unittest`
	def test_05_settle_requires_complete_not_interactive_and_ignores_html_churn(self) -> None:
		interactive = {**FULL, 'readyState': 'interactive'}
		_, _, el_complete = self.__poll([interactive] * 5 + [FULL], settle=1.0)
		self.assertLessEqual(2.5, el_complete)
		now = [1000.0]
		clock = SimpleNamespace(time=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
		sess = mock.Mock()
		sess.send.side_effect = lambda *_a, **_k: {'result': {'value': {**FULL, 'html': f'<html><body><p>Message</p><span data-n={sess.send.call_count}></span></body></html>'}}}
		with mock.patch('Df.Harness.Text.Browser.DomPoller.time', clock):
			data = DomPoller(sess, 'sid', 10.0, settle=1.0).poll()
		self.assertEqual(40, data['textLen'])
		self.assertLess(now[0] - 1000.0, 3.0)
	# @used-by :mod:`unittest`
	def test_06_zero_textlen_shell_does_not_settle_when_settle_positive(self) -> None:
		hidden_shell = {'url': URL, 'html': '<html><body><span aria-hidden="true">Loading</span></body></html>', 'title': 'Portal', 'readyState': 'complete', 'textLen': 0}
		data, _, _ = self.__poll([hidden_shell] * 8 + [FULL], settle=1.0)
		self.assertIn('Message two', data['html'])
	# 2026-12-10 "Defer DomPoller settle readiness while SPA loader classes are present": https://github.com/dmitry-ai/harness/issues/676
	# @used-by :mod:`unittest`
	def test_07_settle_waits_until_spa_loader_classes_clear(self) -> None:
		busy_shell = {'url': URL, 'html': '<html><body><nav>Menu</nav><div class="loader"><svg class="fa-spin"></svg></div></body></html>', 'title': 'Portal', 'readyState': 'complete', 'textLen': 40}
		data, _, _ = self.__poll([busy_shell] * 8 + [FULL], settle=1.0)
		self.assertIn('Message two', data['html'])
		aria_shell = {'url': URL, 'html': '<html><body><nav>Menu</nav><section aria-busy="true"></section></body></html>', 'title': 'Portal', 'readyState': 'complete', 'textLen': 40}
		data_aria, _, _ = self.__poll([aria_shell] * 8 + [FULL], settle=1.0)
		self.assertIn('Message two', data_aria['html'])
	# 2026-12-10 "Defer DomPoller settle readiness while SPA loader classes are present": https://github.com/dmitry-ai/harness/issues/676
	# @used-by :mod:`unittest`
	def test_08_settle_ignores_loader_tokens_inside_head_style_and_script(self) -> None:
		styled_full = {'url': URL, 'html': '<html><head><style>.fa-spin { animation: spin 1s; } .loader { display: block; }</style><script>const x = "<div class=\'loading-block\'></div>";</script></head><body><nav>Support</nav><div>Message two</div></body></html>', 'title': 'Portal', 'readyState': 'complete', 'textLen': 40}
		data, _, elapsed = self.__poll([styled_full], settle=1.0, timeout=15.0)
		self.assertIn('Message two', data['html'])
		self.assertLess(elapsed, 3.0)
if '__main__' == __name__:
	unittest.main()
