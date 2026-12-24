# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Fix Chrome 139 crash when opening chrome://settings in hidden target": https://github.com/dmitry-ai/harness/issues/884
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class LiveChromeSettingsSyncerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_live_chrome_139_inspects_and_syncs_settings_without_crash(self) -> None:
		from Df.Harness.Text.Browser.ChromeSettingsPipeRunner import ChromeSettingsPipeRunner
		from Df.Harness.Text.Browser.ChromeSettingsSyncer import ChromeSettingsSyncer
		from agent_tools.path_registry import load_registry
		from agent_tools.runtime import settings
		chrome_exe = Path(load_registry().expand('${CHROME_EXE}'))
		if not chrome_exe.is_file():
			self.skipTest(f'Chrome executable unavailable: {chrome_exe}')
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 2').mkdir(parents=True)
			runner = ChromeSettingsPipeRunner(settings())
			args_def = ['--no-startup-window', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={udd}', '--profile-directory=Default', '--remote-debugging-pipe']
			runner.apply_profile(chrome_exe=chrome_exe, launch_args=args_def, profile_name='Default', updates={'browser.show_home_button': True}, uninstall_exts=[])
			syncer = ChromeSettingsSyncer(user_data_dir=udd, chrome_exe=chrome_exe)
			preview = syncer.sync(source='Default', target='Profile 2', check=True)
			self.assertTrue(preview['valid'])
			self.assertGreater(preview['source_pref_count'], 20)
			self.assertIn('browser.show_home_button', preview['planned_updates'])
			applied = syncer.sync(source='Default', target='Profile 2', check=False)
			self.assertTrue(applied['valid'])
			self.assertTrue(applied['verified_updates']['browser.show_home_button'])
if '__main__' == __name__:
	unittest.main()