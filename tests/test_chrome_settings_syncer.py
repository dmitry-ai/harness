# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Add sanctioned Chrome profile settings sync command": https://github.com/dmitry-ai/harness/issues/882
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import socket
import subprocess
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from agent_tools.cli_registry import execute_registered
# @used-by :meth:`ChromeSettingsSyncerTests.test_02_filters_non_transferable_and_enforced_prefs_and_diffs_dry_run()`
# @used-by :meth:`ChromeSettingsSyncerTests.test_03_apply_writes_transferable_diffs_verifies_roundtrip_and_uninstalls_ext()`
# @used-by :meth:`ChromeSettingsSyncerTests.test_05_rejects_traversal_identical_profiles_and_failed_uninstalls()`
def _make_runner(profiles: dict[str, dict], reject_keys: set[str] | None=None, reject_exts: set[str] | None=None) -> SimpleNamespace:
	rejected, bad_exts, applied, calls = (set(reject_keys or ()), set(reject_exts or ()), [], [])
	# @used-by :func:`_make_runner()`
	def apply_profile(*, chrome_exe: Path, launch_args: list[str], profile_name: str, updates: dict, uninstall_exts: list[str], timeout: float | None=None) -> dict:
		applied.append((profile_name, dict(updates), list(uninstall_exts)))
		calls.append(('apply', profile_name))
		prof = profiles[profile_name]
		by_key = {p['key']: p for p in prof['prefs']}
		verified, failed, f_uninst = ({}, {}, {})
		for k, val in sorted(updates.items()):
			if k in rejected:
				failed[k] = {'expected': val, 'actual': by_key.get(k, {}).get('value'), 'reason': 'rejected'}
			else:
				by_key.setdefault(k, {'key': k, 'type': 'BOOLEAN', 'value': val})['value'] = val
				verified[k] = val
		removed = []
		for eid in uninstall_exts:
			if eid in bad_exts:
				f_uninst[eid] = 'uninstall_denied'
			else:
				removed.append(eid)
		prof['extensions'] = [e for e in prof.get('extensions', []) if e['id'] not in removed]
		return {'failed': failed, 'failed_uninstalls': f_uninst, 'uninstalled': removed, 'verified': verified}
	# @used-by :func:`_make_runner()`
	def inspect_profile(*, chrome_exe: Path, launch_args: list[str], profile_name: str, include_extensions: bool, timeout: float | None=None) -> dict:
		calls.append(('inspect', profile_name))
		prof = profiles[profile_name]
		return {'prefs': list(prof['prefs']), 'extensions': list(prof.get('extensions', [])) if include_extensions else []}
	return SimpleNamespace(applied=applied, apply_profile=apply_profile, calls=calls, inspect_profile=inspect_profile)
class ChromeSettingsSyncerTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_cli_registers_chrome_sync_settings_and_refuses_running_chrome(self) -> None:
		from Df.Harness.lib.cli_registry_handlers import dfh_exec_chrome_sync_settings
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 9').mkdir(parents=True)
			srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
			srv.bind(('127.0.0.1', 0))
			srv.listen(4)
			port = srv.getsockname()[1]
			try:
				(udd / 'DevToolsActivePort').write_text(f'{port}\n/devtools/browser/test\n', encoding='utf-8')
				args = SimpleNamespace(command='chrome-sync-settings', source='Default', target='Profile 9', check=True, user_data_dir=udd, chrome=None, exclude_prefix=[], uninstall_ext=[], include_extensions=True)
				handled, payload, code = execute_registered(args)
				self.assertEqual(payload['chrome_running'], dfh_exec_chrome_sync_settings(args)['chrome_running'])
			finally:
				srv.close()
		self.assertTrue(handled)
		self.assertEqual(2, code)
		self.assertFalse(payload['valid'])
		self.assertTrue(payload['chrome_running'])
	# @used-by :mod:`unittest`
	def test_02_filters_non_transferable_and_enforced_prefs_and_diffs_dry_run(self) -> None:
		from Df.Harness.Text.Browser.ChromeSettingsSyncer import ChromeSettingsSyncer
		runner = _make_runner({
			'Default': {
				'prefs': [
					{'key': 'browser.show_home_button', 'type': 'BOOLEAN', 'value': True},
					{'key': 'lens.overlay_enabled', 'type': 'BOOLEAN', 'value': False},
					{'key': 'signin.allowed', 'type': 'BOOLEAN', 'value': True},
					{'key': 'profile.name', 'type': 'STRING', 'value': 'Person 0'},
					{'key': 'component_updates.enabled', 'type': 'BOOLEAN', 'value': False, 'enforcement': 'ENFORCED'},
				],
				'extensions': [{'id': 'df-id', 'name': 'Df', 'state': 'ENABLED'}],
			},
			'Profile 9': {
				'prefs': [
					{'key': 'browser.show_home_button', 'type': 'BOOLEAN', 'value': False},
					{'key': 'lens.overlay_enabled', 'type': 'BOOLEAN', 'value': True},
					{'key': 'signin.allowed', 'type': 'BOOLEAN', 'value': False},
					{'key': 'profile.name', 'type': 'STRING', 'value': 'Person 9'},
					{'key': 'component_updates.enabled', 'type': 'BOOLEAN', 'value': True},
				],
				'extensions': [{'id': 'adobe-id', 'name': 'Adobe', 'state': 'ENABLED'}],
			},
		})
		with tempfile.TemporaryDirectory() as td:
			udd, exe = (Path(td) / 'udd', Path(td) / 'chrome.exe')
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 9').mkdir(parents=True)
			exe.write_bytes(b'mz')
			res = ChromeSettingsSyncer(user_data_dir=udd, chrome_exe=exe, runner=runner).sync(source='Default', target='Profile 9', check=True, include_extensions=True)
		self.assertTrue(res['valid'])
		self.assertEqual([], runner.applied)
		self.assertEqual(['browser.show_home_button', 'lens.overlay_enabled'], sorted(res['planned_updates']))
		self.assertIn('signin.allowed', res['skipped_keys'])
		self.assertIn('profile.name', res['skipped_keys'])
		self.assertIn('component_updates.enabled', res['skipped_keys'])
		self.assertEqual(['adobe-id'], [e['id'] for e in res['target_extensions']])
	# @used-by :mod:`unittest`
	def test_03_apply_writes_transferable_diffs_verifies_roundtrip_and_uninstalls_ext(self) -> None:
		from Df.Harness.Text.Browser.ChromeSettingsSyncer import ChromeSettingsSyncer
		runner = _make_runner({
			'Default': {
				'prefs': [
					{'key': 'browser.show_home_button', 'type': 'BOOLEAN', 'value': True},
					{'key': 'search.suggest_enabled', 'type': 'BOOLEAN', 'value': False},
					{'key': 'readonly.pref', 'type': 'BOOLEAN', 'value': True},
				],
				'extensions': [],
			},
			'Profile 9': {
				'prefs': [
					{'key': 'browser.show_home_button', 'type': 'BOOLEAN', 'value': False},
					{'key': 'search.suggest_enabled', 'type': 'BOOLEAN', 'value': True},
					{'key': 'readonly.pref', 'type': 'BOOLEAN', 'value': False},
				],
				'extensions': [{'id': 'efaidnbmnnnibpcajpcglclefindmkaj', 'name': 'Adobe Acrobat', 'state': 'ENABLED'}],
			},
		}, reject_keys={'readonly.pref'})
		with tempfile.TemporaryDirectory() as td:
			udd, exe = (Path(td) / 'udd', Path(td) / 'chrome.exe')
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 9').mkdir(parents=True)
			exe.write_bytes(b'mz')
			res = ChromeSettingsSyncer(user_data_dir=udd, chrome_exe=exe, runner=runner).sync(source='Default', target='Profile 9', check=False, uninstall_exts=['efaidnbmnnnibpcajpcglclefindmkaj'], include_extensions=True)
		self.assertTrue(res['valid'])
		self.assertEqual({'browser.show_home_button': True, 'search.suggest_enabled': False}, res['verified_updates'])
		self.assertIn('readonly.pref', res['failed_updates'])
		self.assertEqual(['efaidnbmnnnibpcajpcglclefindmkaj'], res['uninstalled_extensions'])
	# @used-by :mod:`unittest`
	def test_04_missing_profile_or_executable_fails_closed(self) -> None:
		from Df.Harness.Text.Browser.ChromeSettingsSyncer import ChromeSettingsSyncer
		with tempfile.TemporaryDirectory() as td:
			udd, exe = (Path(td) / 'udd', Path(td) / 'chrome.exe')
			(udd / 'Default').mkdir(parents=True)
			exe.write_bytes(b'mz')
			res = ChromeSettingsSyncer(user_data_dir=udd, chrome_exe=exe).sync(source='Default', target='Profile 9', check=True)
		self.assertFalse(res['valid'])
		self.assertIn('Profile 9', res['error'])
	# @used-by :mod:`unittest`
	def test_05_rejects_traversal_identical_profiles_and_failed_uninstalls(self) -> None:
		from Df.Harness.Text.Browser.ChromeSettingsSyncer import ChromeSettingsSyncer
		with tempfile.TemporaryDirectory() as td:
			udd, exe = (Path(td) / 'udd', Path(td) / 'chrome.exe')
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 9').mkdir(parents=True)
			exe.write_bytes(b'mz')
			syncer = ChromeSettingsSyncer(user_data_dir=udd, chrome_exe=exe)
			self.assertFalse(syncer.sync(source='..', target='Profile 9', check=True)['valid'])
			self.assertFalse(syncer.sync(source='Default', target='Default', check=True)['valid'])
			fail_runner = _make_runner({'Default': {'prefs': [], 'extensions': []}, 'Profile 9': {'prefs': [], 'extensions': [{'id': 'bad-ext'}]}}, reject_exts={'bad-ext'})
			res_fail = ChromeSettingsSyncer(user_data_dir=udd, chrome_exe=exe, runner=fail_runner).sync(source='Default', target='Profile 9', check=False, uninstall_exts=['bad-ext'])
		self.assertFalse(res_fail['valid'])
		self.assertIn('bad-ext', res_fail['failed_uninstalls'])
		self.assertEqual(['inspect', 'inspect', 'apply', 'inspect'], [c[0] for c in fail_runner.calls])
	# @used-by :mod:`unittest`
	def test_06_pipe_runner_kills_process_tree_on_timeout(self) -> None:
		from Df.Harness.Text.Browser.ChromeSettingsPipeRunner import ChromeSettingsPipeRunner
		fake_proc = mock.MagicMock()
		fake_proc.communicate.side_effect = subprocess.TimeoutExpired(cmd='node', timeout=1.0)
		with mock.patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.dfh_node_binary', return_value='node'), mock.patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.subprocess.Popen', return_value=fake_proc), mock.patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.ProcessTree') as pt_cls:
			with self.assertRaises(subprocess.TimeoutExpired):
				ChromeSettingsPipeRunner({}).inspect_profile(chrome_exe=Path('chrome.exe'), launch_args=[], profile_name='Default', include_extensions=False, timeout=1.0)
		pt_cls.assert_called_once_with(fake_proc)
		pt_cls.return_value.kill.assert_called_once_with()
	# @used-by :mod:`unittest`
	def test_07_pipe_runner_apply_profile_parses_stdout_json(self) -> None:
		from Df.Harness.Text.Browser.ChromeSettingsPipeRunner import ChromeSettingsPipeRunner
		fake_proc = mock.MagicMock()
		fake_proc.returncode = 0
		fake_proc.communicate.return_value = ('{"failed":{},"failed_uninstalls":{},"uninstalled":["ext1"]}\n', '')
		with mock.patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.dfh_node_binary', return_value='node'), mock.patch('Df.Harness.Text.Browser.ChromeSettingsPipeRunner.subprocess.Popen', return_value=fake_proc):
			res = ChromeSettingsPipeRunner({}).apply_profile(chrome_exe=Path('chrome.exe'), launch_args=[], profile_name='Profile 9', updates={'a': True}, uninstall_exts=['ext1'], timeout=5.0)
		self.assertEqual(['ext1'], res['uninstalled'])
if '__main__' == __name__:
	unittest.main()