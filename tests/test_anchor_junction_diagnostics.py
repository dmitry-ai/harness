# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-10 "Restore the stable M-2A extension path from the anchor diagnostics": https://github.com/dmitry-ai/harness/issues/671
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import override
import os
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from Df.Harness.Text.Browser.AnchorStatusChecker import AnchorStatusChecker
from Df.Harness.Text.Browser.PreflightChecker import PreflightChecker
from test_opener_tab_creation import _OpenerFakeCdp
class AnchorJunctionDiagnosticsTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.base = Path(self.temp.name).resolve()
		self.ext = self.base / 'v2' / 'browser_extension'
		self.ext.mkdir(parents=True)
		(self.ext / 'manifest.json').write_text('{"name": "Harness Profile Anchor"}', encoding='utf-8')
		self.stable = self.base / 'v1' / 'browser_extension'
		self.root = self.base / 'project'
		self.root.mkdir()
		self.browser = _OpenerFakeCdp()
		self.browser.user_data_dir = str(self.root)
	# @used-by :meth:`AnchorJunctionDiagnosticsTests.test_01_preflight_restores_the_stable_path_and_reports_it()`
	# @used-by :meth:`AnchorJunctionDiagnosticsTests.test_02_anchor_status_reports_the_restored_junction()`
	# @used-by :meth:`AnchorJunctionDiagnosticsTests.test_03_a_real_directory_is_reported_blocked_and_left_alone()`
	# @used-by :meth:`AnchorJunctionDiagnosticsTests.test_04_profile_without_stable_path_reports_no_junction()`
	def __cfg(self, **profile) -> dict:
		base = {'path': str(self.root), 'argument': '--user-data-dir', 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}
		session = {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {**base, **profile}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}
		return deepcopy({'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': session}}}})
	# @used-by :meth:`AnchorJunctionDiagnosticsTests.test_01_preflight_restores_the_stable_path_and_reports_it()`
	# @used-by :meth:`AnchorJunctionDiagnosticsTests.test_03_a_real_directory_is_reported_blocked_and_left_alone()`
	# @used-by :meth:`AnchorJunctionDiagnosticsTests.test_04_profile_without_stable_path_reports_no_junction()`
	def __preflight(self, cfg: dict) -> dict:
		return PreflightChecker({'session_id': 'chrome-default'}, config=cfg, http_get=self.browser.get, cdp_call=self.browser.call, require_target=False).check()
	# @used-by :mod:`unittest`
	def test_01_preflight_restores_the_stable_path_and_reports_it(self) -> None:
		report = self.__preflight(self.__cfg(extension_path=str(self.ext), extension_stable_path=str(self.stable)))
		self.assertEqual('created', report['anchor_junction']['status'])
		self.assertTrue((self.stable / 'manifest.json').is_file())
		self.assertEqual('ok', self.__preflight(self.__cfg(extension_path=str(self.ext), extension_stable_path=str(self.stable)))['anchor_junction']['status'])
	# @used-by :mod:`unittest`
	def test_02_anchor_status_reports_the_restored_junction(self) -> None:
		cfg = self.__cfg(extension_path=str(self.ext), extension_stable_path=str(self.stable))
		res = AnchorStatusChecker(session_id='chrome-default', config=cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertEqual('created', res['anchor_junction']['status'])
		self.assertTrue((self.stable / 'manifest.json').is_file())
	# @used-by :mod:`unittest`
	def test_03_a_real_directory_is_reported_blocked_and_left_alone(self) -> None:
		self.stable.mkdir(parents=True)
		(self.stable / 'mine.txt').write_text('mine', encoding='utf-8')
		report = self.__preflight(self.__cfg(extension_path=str(self.ext), extension_stable_path=str(self.stable)))
		self.assertEqual('blocked', report['anchor_junction']['status'])
		self.assertEqual('mine', (self.stable / 'mine.txt').read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_04_profile_without_stable_path_reports_no_junction(self) -> None:
		report = self.__preflight(self.__cfg(extension_path=str(self.ext)))
		self.assertIsNone(report.get('anchor_junction'))
		self.assertFalse(os.path.lexists(self.stable))
if '__main__' == __name__:
	unittest.main()
