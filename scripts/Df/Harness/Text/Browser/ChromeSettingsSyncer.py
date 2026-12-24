# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Add sanctioned Chrome profile settings sync command": https://github.com/dmitry-ai/harness/issues/882
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
from Df.Harness.Text.Browser.ChromeSettingsPipeRunner import ChromeSettingsPipeRunner
from agent_tools.path_registry import load_registry
from agent_tools.runtime import settings
import json
import time
class ChromeSettingsSyncer:
	LOCK_DRAIN_SECONDS = 5.0
	NON_TRANSFERABLE_KEYS = frozenset({'browser.window_placement', 'profile.avatar_index', 'profile.default_avatar_fill_color', 'profile.default_avatar_stroke_color', 'profile.gaia_info_picture_url', 'profile.name', 'profile.shortcut_name', 'profile.using_default_avatar', 'profile.using_default_name'})
	NON_TRANSFERABLE_PREFIXES = ('account_', 'extensions.', 'gaia.', 'google.services.', 'profile.info_cache', 'profile.managed_', 'session.', 'signin.', 'sync.')
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_sync_settings()`
	# @used-by :meth:`live.test_live_chrome_settings_syncer.LiveChromeSettingsSyncerTests.test_01_live_chrome_139_inspects_and_syncs_settings_without_crash()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_02_filters_non_transferable_and_enforced_prefs_and_diffs_dry_run()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_03_apply_writes_transferable_diffs_verifies_roundtrip_and_uninstalls_ext()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_04_missing_profile_or_executable_fails_closed()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_05_rejects_traversal_identical_profiles_and_failed_uninstalls()`
	def __init__(self, *, user_data_dir: Path | str | None=None, chrome_exe: Path | str | None=None, config: dict | None=None, runner: Any=None, timeout: float=ChromeSettingsPipeRunner.DEFAULT_TIMEOUT) -> None:
		self.__config = settings() if None is config else config
		reg = load_registry()
		browser = (self.__config.get('text') or {}).get('browser') or {}
		prof_cfg = ((browser.get('sessions') or {}).get(browser.get('primary_session_id') or 'chrome-default') or {}).get('profile') or {}
		self.__user_data_dir = Path(user_data_dir) if None is not user_data_dir else Path(prof_cfg.get('path') or reg.expand('${CHROME_PROFILE_DIR}'))
		self.__chrome_exe = Path(chrome_exe) if None is not chrome_exe else Path(reg.expand('${CHROME_EXE}'))
		self.__runner = ChromeSettingsPipeRunner(self.__config) if None is runner else runner
		self.__timeout = float(timeout)
	# @used-by :meth:`ChromeSettingsSyncer.__compute_diff()`
	@classmethod
	def __is_transferable(cls, pref: dict, target_pref: dict | None, extra_excludes: tuple[str, ...]) -> bool:
		key = str(pref.get('key') or '')
		enforced = 'ENFORCED' == pref.get('enforcement') or bool(pref.get('userControlDisabled'))
		tgt_enforced = None is not target_pref and ('ENFORCED' == target_pref.get('enforcement') or bool(target_pref.get('userControlDisabled')))
		blocked_prefix = any((key.startswith(p) for p in (*cls.NON_TRANSFERABLE_PREFIXES, *extra_excludes)))
		return bool(key) and (not enforced) and (not tgt_enforced) and (key not in cls.NON_TRANSFERABLE_KEYS) and (not blocked_prefix)
	# @used-by :meth:`ChromeSettingsSyncer.__preflight_error()`
	@staticmethod
	def __is_valid_profile_name(name: str) -> bool:
		clean = str(name or '')
		p = Path(clean)
		return bool(clean.strip()) and clean == clean.strip() and 1 == len(p.parts) and clean not in ('.', '..') and (not any((ch in clean for ch in ('/', '\\', ':'))))
	# @used-by :meth:`ChromeSettingsSyncer.__apply_and_verify()`
	@staticmethod
	def __verify_applied_prefs(planned: dict, after_prefs: list[dict], initial_failed: dict) -> tuple[dict, dict]:
		after_map = {str(p['key']): p.get('value') for p in after_prefs if isinstance(p, dict) and p.get('key')}
		verified, failed = ({}, dict(initial_failed))
		for k, expected in sorted(planned.items()):
			if k in failed:
				continue
			actual = after_map.get(k)
			if json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True):
				verified[k] = expected
			else:
				failed[k] = {'actual': actual, 'expected': expected, 'reason': 'persisted_readback_mismatch'}
		return (verified, failed)
	# @used-by :meth:`ChromeSettingsSyncer.__sync_in_slot()`
	def __apply_and_verify(self, target: str, planned: dict, uninstall_exts: tuple[str, ...], include_extensions: bool, installer: ChromeExtensionInstaller) -> dict:
		self.__assert_lock_clear(installer, f'before apply on {target}')
		res = self.__runner.apply_profile(chrome_exe=self.__chrome_exe, launch_args=self.__build_launch_args(target), profile_name=target, updates=planned, uninstall_exts=list(uninstall_exts), timeout=self.__timeout)
		self.__assert_lock_clear(installer, f'before post-apply readback on {target}')
		after = self.__runner.inspect_profile(chrome_exe=self.__chrome_exe, launch_args=self.__build_launch_args(target), profile_name=target, include_extensions=include_extensions or bool(uninstall_exts), timeout=self.__timeout)
		verified, failed = self.__verify_applied_prefs(planned, after.get('prefs') or [], res.get('failed') or {})
		rem_ids = {str(e.get('id')) for e in (after.get('extensions') or []) if isinstance(e, dict)}
		f_uninst = dict(res.get('failed_uninstalls') or {})
		for eid in uninstall_exts:
			if eid in rem_ids and eid not in f_uninst:
				f_uninst[eid] = 'still_present_on_persisted_readback'
		uninstalled = [eid for eid in uninstall_exts if eid not in f_uninst]
		return {'failed': failed, 'failed_uninstalls': f_uninst, 'target_extensions': after.get('extensions') or [], 'uninstalled': uninstalled, 'verified': verified}
	# @used-by :meth:`ChromeSettingsSyncer.__apply_and_verify()`
	# @used-by :meth:`ChromeSettingsSyncer.__sync_in_slot()`
	def __assert_lock_clear(self, installer: ChromeExtensionInstaller, stage: str) -> None:
		deadline = time.monotonic() + self.LOCK_DRAIN_SECONDS
		while installer.is_chrome_running() and time.monotonic() < deadline:
			time.sleep(0.1)
		if installer.is_chrome_running():
			raise RuntimeError(f'Chrome lockfile or DevToolsActivePort remained active {stage} (EXEC-3)')
	# @used-by :meth:`ChromeSettingsSyncer.__apply_and_verify()`
	# @used-by :meth:`ChromeSettingsSyncer.__sync_in_slot()`
	def __build_launch_args(self, profile_name: str) -> list[str]:
		return ['--no-startup-window', '--no-first-run', '--no-default-browser-check', f'--user-data-dir={self.__user_data_dir}', f'--profile-directory={profile_name}', '--remote-debugging-pipe']
	# @used-by :meth:`ChromeSettingsSyncer.__sync_in_slot()`
	def __compute_diff(self, src_prefs: list[dict], dst_prefs: list[dict], extra_excludes: tuple[str, ...]) -> tuple[dict, dict, list[str]]:
		src_map = {str(p['key']): p for p in src_prefs if isinstance(p, dict) and p.get('key')}
		dst_map = {str(p['key']): p for p in dst_prefs if isinstance(p, dict) and p.get('key')}
		planned, diffs, skipped = ({}, {}, [])
		for key in sorted(src_map):
			sp, dp = (src_map[key], dst_map.get(key))
			if not self.__is_transferable(sp, dp, extra_excludes):
				skipped.append(key)
			elif None is dp or sp.get('value') != dp.get('value'):
				planned[key] = sp.get('value')
				diffs[key] = {'source': sp.get('value'), 'target': None if None is dp else dp.get('value'), 'type': sp.get('type')}
		return (planned, diffs, skipped)
	# @used-by :meth:`ChromeSettingsSyncer.__sync_in_slot()`
	def __preflight_error(self, source: str, target: str, installer: ChromeExtensionInstaller) -> tuple[bool, str | None]:
		running = installer.is_chrome_running()
		err: str | None = None
		if running:
			err = 'Chrome is currently running on user_data_dir; close Chrome before syncing settings (EXEC-3)'
		elif not self.__is_valid_profile_name(source) or not self.__is_valid_profile_name(target):
			err = 'Profile directory names must be non-empty single path components without traversal characters'
		elif source == target:
			err = f'Source and target Chrome profiles must differ: {source}'
		elif not self.__chrome_exe.is_file():
			err = f'Chrome executable not found: {self.__chrome_exe}'
		elif not (self.__user_data_dir / source).is_dir():
			err = f'Source Chrome profile directory not found: {source}'
		elif not (self.__user_data_dir / target).is_dir():
			err = f'Target Chrome profile directory not found: {target}'
		return (running, err)
	# @used-by :meth:`ChromeSettingsSyncer.sync()`
	def __sync_in_slot(self, source: str, target: str, check: bool, exclude_prefixes: tuple[str, ...], uninstall_exts: tuple[str, ...], include_extensions: bool) -> dict:
		installer = ChromeExtensionInstaller(user_data_dir=self.__user_data_dir, chrome_exe=self.__chrome_exe, config=self.__config)
		running, err = self.__preflight_error(source, target, installer)
		base = {'check': bool(check), 'chrome_exe': str(self.__chrome_exe), 'chrome_running': running, 'source': source, 'target': target, 'user_data_dir': str(self.__user_data_dir)}
		if None is not err:
			r = {**base, 'error': err, 'valid': False}
		else:
			self.__assert_lock_clear(installer, f'before inspect on {source}')
			src_snap = self.__runner.inspect_profile(chrome_exe=self.__chrome_exe, launch_args=self.__build_launch_args(source), profile_name=source, include_extensions=include_extensions, timeout=self.__timeout)
			self.__assert_lock_clear(installer, f'before inspect on {target}')
			dst_snap = self.__runner.inspect_profile(chrome_exe=self.__chrome_exe, launch_args=self.__build_launch_args(target), profile_name=target, include_extensions=include_extensions, timeout=self.__timeout)
			planned, diffs, skipped = self.__compute_diff(src_snap.get('prefs') or [], dst_snap.get('prefs') or [], exclude_prefixes)
			need_apply = (not check) and (bool(planned) or bool(uninstall_exts))
			apply_res = self.__apply_and_verify(target, planned, uninstall_exts, include_extensions, installer) if need_apply else {'failed': {}, 'failed_uninstalls': {}, 'target_extensions': dst_snap.get('extensions') or [], 'uninstalled': [], 'verified': {}}
			ok = (not apply_res['failed_uninstalls']) and (check or (not planned) or bool(apply_res['verified']))
			r = {**base, 'diffs': diffs, 'failed_uninstalls': apply_res['failed_uninstalls'], 'failed_updates': apply_res['failed'], 'planned_updates': planned, 'skipped_keys': skipped, 'source_extensions': src_snap.get('extensions') or [], 'source_pref_count': len(src_snap.get('prefs') or []), 'target_extensions': apply_res['target_extensions'], 'target_pref_count': len(dst_snap.get('prefs') or []), 'uninstalled_extensions': apply_res['uninstalled'], 'valid': ok, 'verified_updates': apply_res['verified']}
		return r
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_chrome_sync_settings()`
	# @used-by :meth:`live.test_live_chrome_settings_syncer.LiveChromeSettingsSyncerTests.test_01_live_chrome_139_inspects_and_syncs_settings_without_crash()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_02_filters_non_transferable_and_enforced_prefs_and_diffs_dry_run()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_03_apply_writes_transferable_diffs_verifies_roundtrip_and_uninstalls_ext()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_04_missing_profile_or_executable_fails_closed()`
	# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_05_rejects_traversal_identical_profiles_and_failed_uninstalls()`
	# @uses :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.browser_slot()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromeSettingsPipeRunner.ChromeSettingsPipeRunner.apply_profile()`
	# @uses :meth:`Df.Harness.Text.Browser.ChromeSettingsPipeRunner.ChromeSettingsPipeRunner.inspect_profile()`
	def sync(self, *, source: str, target: str, check: bool=True, exclude_prefixes: list[str] | tuple[str, ...]=(), uninstall_exts: list[str] | tuple[str, ...]=(), include_extensions: bool=True) -> dict:
		with WorkerSemaphore.browser_slot():
			r = self.__sync_in_slot(source, target, check, tuple(exclude_prefixes), tuple(uninstall_exts), include_extensions)
		return r