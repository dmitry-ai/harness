# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
from __future__ import annotations
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from Df.Harness.Text.Browser.AnchorStatusChecker import AnchorStatusChecker
from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
from Df.Harness.Upwork.CliRunner import CliRunner
from agent_tools.text_browser import browser_anchor_status
from test_multiprofile_harness_anchor import EXT_ID, _MultiAnchorCdp
class MultiProfileHarnessInstallerTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self) -> None:
		self.temp = tempfile.TemporaryDirectory()
		self.addCleanup(self.temp.cleanup)
		self.root = Path(self.temp.name).resolve()
		self.browser = _MultiAnchorCdp()
		self.browser.profile_by_anchor = {'off-def': 'Default', 'off-p9': None}
		self.cfg = {'workspace_root': str(self.root), 'platforms': {'antigravity': {'browser': {'cdp_port': 9222}}}, 'text': {'browser': {'primary_session_id': 'chrome-default', 'sessions': {'chrome-default': {'surface': 'browser', 'endpoint': 'http://127.0.0.1:9222', 'profile': {'path': str(self.root), 'argument': '--user-data-dir', 'extension_id': EXT_ID, 'sentinel_origin': 'https://harness-profile.invalid', 'sentinel_cookie_name': '__harness_primary_profile'}, 'target_url_patterns': ['https://*', 'http://*'], 'allowed_operations': ['read', 'screenshot', 'create', 'navigate', 'write', 'close']}}}}}
	# @used-by :mod:`unittest`
	def test_01_pipe_runner_receives_profile_name_and_harness_ext_id_with_set_profile_script(self) -> None:
		udd, chrome = (self.root / 'udd', self.root / 'chrome.exe')
		(udd / 'Default').mkdir(parents=True)
		(udd / 'Profile 9').mkdir(parents=True)
		chrome.write_bytes(b'MZ')
		df_dir, h_dir = (self.root / 'Df', self.root / 'Harness')
		df_dir.mkdir()
		h_dir.mkdir()
		seen: list[dict] = []
		scripts: list[str] = []
		# @used-by :meth:`MultiProfileHarnessInstallerTests.test_01_pipe_runner_receives_profile_name_and_harness_ext_id_with_set_profile_script()`
		@contextmanager
		def fake_slot(**_kw):
			yield {'reserved': True}
		# @used-by :meth:`MultiProfileHarnessInstallerTests.test_01_pipe_runner_receives_profile_name_and_harness_ext_id_with_set_profile_script()`
		def fake_run(argv, **kw):
			cfg = json.loads(kw['env']['HARNESS_EXT_INSTALL_CFG'])
			seen.append(cfg)
			scripts.append(argv[3])
			out = [{'extension_id': 'nmmeaikfjnlboclcmfeopfifnhcboakn', 'path': str(df_dir)}, {'extension_id': EXT_ID, 'path': str(h_dir), 'profile_directory': cfg['profileName']}]
			return subprocess.CompletedProcess(argv, 0, stdout=json.dumps(out), stderr='')
		with patch('Df.Harness.Text.Browser.ChromePipeRunner.WorkerSemaphore.browser_slot', side_effect=fake_slot), patch('Df.Harness.Text.Browser.ChromePipeRunner.subprocess.run', side_effect=fake_run), patch('Df.Harness.Text.Browser.ChromePipeRunner.dfh_node_binary', return_value='node'):
			res = ChromeExtensionInstaller(user_data_dir=udd, chrome_exe=chrome, df_extension_dir=df_dir, harness_extension_dir=h_dir, config=self.cfg).install(check=False)
		self.assertTrue(res['valid'])
		self.assertEqual(['Default', 'Profile 9'], [c['profileName'] for c in seen])
		self.assertTrue(all((EXT_ID == c['harnessExtensionId'] for c in seen)))
		self.assertIn('setProfile', scripts[0])
		self.assertIn('__harnessBroker', scripts[0])
	# @used-by :mod:`unittest`
	def test_02_anchor_status_checker_binds_live_profile_anchor_and_verifies_m2a(self) -> None:
		res = AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 9', bind_anchor_tab='tab-p9', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
		self.assertTrue(res['valid'], res)
		self.assertTrue(res['anchor_bound'])
		self.assertEqual('Profile 9', self.browser.profile_by_anchor['off-p9'])
		self.assertEqual('off-p9', res['target_profile']['anchor_target_id'])
		self.assertEqual('M-2A:extension-offscreen-anchor', res['target_profile']['evidence_method'])
		self.assertIn('Profile 9', res['profile_anchors'])
	# @used-by :mod:`unittest`
	def test_03_bind_anchor_tab_fails_closed_when_context_lacks_harness_extension(self) -> None:
		self.browser.targets = [t for t in self.browser.targets if 'off-p9' != t['id']]
		with self.assertRaises(PermissionError):
			AnchorStatusChecker(session_id='chrome-default', chrome_profile='Profile 9', bind_anchor_tab='tab-p9', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call).check()
	# @used-by :mod:`unittest`
	def test_04_browser_anchor_cli_parses_and_forwards_bind_anchor_tab(self) -> None:
		parser = CliRunner._CliRunner__build_parser(deepcopy(self.cfg), self.root, 'test')
		parsed = parser.parse_args(['browser-anchor', '--chrome-profile', 'Profile 9', '--bind-anchor-tab', 'off-p9'])
		self.assertEqual('Profile 9', parsed.chrome_profile)
		self.assertEqual('off-p9', parsed.bind_anchor_tab)
		res = browser_anchor_status(session_id='chrome-default', chrome_profile='Profile 9', bind_anchor_tab='off-p9', config=self.cfg, http_get=self.browser.get, cdp_call=self.browser.call)
		self.assertTrue(res['valid'])
		self.assertTrue(res['anchor_bound'])
		self.assertEqual('Profile 9', res['target_profile']['chrome_profile'])
if '__main__' == __name__:
	unittest.main()