# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import os
# 2026-12-10 "Keep a stable ASCII path to the M-2A extension folder": https://github.com/dmitry-ai/harness/issues/671
class AnchorExtensionJunction:
	# @used-by :meth:`AnchorExtensionJunction.from_profile()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_01_missing_stable_path_becomes_a_junction_to_the_current_extension_folder()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_02_stale_junction_is_repointed_without_touching_the_old_target()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_03_real_directory_and_missing_target_are_reported_without_changes()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_04_check_mode_reports_without_creating_and_config_without_keys_is_skipped()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_04_live_chrome_139_loads_extension_via_ascii_junction_and_syncs_http_and_js()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_06_standalone_manifest_key_http_matches_and_app_version_without_cli_ua()`
	def __init__(self, stable_path, extension_path):
		self.__stable = Path(stable_path)
		self.__ext = Path(extension_path)
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_01_missing_stable_path_becomes_a_junction_to_the_current_extension_folder()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_02_stale_junction_is_repointed_without_touching_the_old_target()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_03_real_directory_and_missing_target_are_reported_without_changes()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_04_check_mode_reports_without_creating_and_config_without_keys_is_skipped()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_04_live_chrome_139_loads_extension_via_ascii_junction_and_syncs_http_and_js()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_05_bad_feed_preserves_cached_version_and_dynamic_update_propagates_to_http_and_js()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_06_standalone_manifest_key_http_matches_and_app_version_without_cli_ua()`
	def ensure(self, *, check: bool=False) -> dict:
		state = self.__state()
		status = state
		if not check and state in ('missing', 'stale'):
			if 'stale' == state:
				self.__unlink()
			self.__link()
			status = 'created' if 'missing' == state else 'repointed'
		return {'status': status, 'path': str(self.__stable), 'target': str(self.__ext)}
	# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_install_global()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_06_from_config_reads_the_primary_session_profile()`
	@staticmethod
	def from_config(config: dict) -> AnchorExtensionJunction | None:
		browser = (config.get('text') or {}).get('browser') or {}
		session = (browser.get('sessions') or {}).get(browser.get('primary_session_id')) or {}
		return AnchorExtensionJunction.from_profile(session.get('profile'))
	# @used-by :meth:`AnchorExtensionJunction.from_config()`
	# @used-by :meth:`AnchorExtensionJunction.from_user_agent_config()`
	# @used-by :meth:`AnchorExtensionJunction.restore()`
	# @used-by :meth:`test_anchor_extension_junction.AnchorExtensionJunctionTests.test_04_check_mode_reports_without_creating_and_config_without_keys_is_skipped()`
	@staticmethod
	def from_profile(profile) -> AnchorExtensionJunction | None:
		p = profile if isinstance(profile, dict) else {}
		ext, stable = (p.get('extension_path'), p.get('extension_stable_path'))
		return AnchorExtensionJunction(stable, ext) if isinstance(ext, str) and ext and isinstance(stable, str) and stable else None
	# 2026-12-14 "Implement multi-profile Chrome 139 MV3 User-Agent and Client Hints extension": https://github.com/dmitry-ai/harness/issues/730
	# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_install_global()`
	# @used-by :meth:`test_chrome_ua_extension.ChromeUaExtensionTests.test_01_paths_and_runtime_register_ua_extension_and_ascii_junction()`
	@staticmethod
	def from_user_agent_config(config: dict) -> AnchorExtensionJunction | None:
		browser = (config.get('text') or {}).get('browser') or {}
		return AnchorExtensionJunction.from_profile(browser.get('user_agent_extension'))
	# @used-by :meth:`AnchorExtensionJunction.ensure()`
	def __link(self) -> None:
		self.__stable.parent.mkdir(parents=True, exist_ok=True)
		if 'nt' == os.name:
			import _winapi
			_winapi.CreateJunction(str(self.__ext), str(self.__stable))
		else:
			os.symlink(self.__ext, self.__stable, target_is_directory=True)
	# 2026-12-10 "Restore the stable M-2A extension path from the anchor diagnostics": https://github.com/dmitry-ai/harness/issues/671
	# @used-by :meth:`Df.Harness.Text.Browser.GuardedCdp.GuardedCdp.__restore_anchor_path()`
	# @used-by :meth:`Df.Harness.Text.Browser.PreflightChecker.PreflightChecker.__restore_anchor()`
	@staticmethod
	def restore(profile) -> dict | None:
		junction, r = (AnchorExtensionJunction.from_profile(profile), None)
		if None is not junction:
			try:
				r = junction.ensure()
			except OSError as err:
				r = {'status': 'error', 'detail': str(err)}
		return r
	# @used-by :meth:`AnchorExtensionJunction.ensure()`
	def __state(self) -> str:
		s = self.__stable
		if not self.__ext.is_dir():
			r = 'target_missing'
		elif not os.path.lexists(s):
			r = 'missing'
		elif s.is_dir() and os.path.samefile(s, self.__ext):
			r = 'ok'
		else:
			r = 'stale' if s.is_symlink() or s.is_junction() else 'blocked'
		return r
	# @used-by :meth:`AnchorExtensionJunction.ensure()`
	def __unlink(self) -> None:
		if self.__stable.is_junction():
			os.rmdir(self.__stable)
		else:
			self.__stable.unlink()
