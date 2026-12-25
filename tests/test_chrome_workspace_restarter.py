# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import sys
import tempfile
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from agent_tools.cli_registry import execute_registered
class _FakeWindowAdapter:
	# @used-by :meth:`ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	# @used-by :meth:`ChromeWorkspaceRestarterTests.test_03_restart_fails_closed_when_graceful_exit_or_lock_drain_fails()`
	def __init__(self, *, exit_ok: bool=True, snapshot: dict | None=None) -> None:
		self.calls: list[tuple[str, object]] = []
		self.exit_ok = exit_ok
		self.snapshot = snapshot or {'active_profiles': ['Default', 'Profile 9'], 'cdp_active': False, 'pids': [43756], 'windows': [{'hwnd': 101, 'minimized': False, 'normal_rect': [0, 0, 1200, 800], 'rect': [-4, -4, 1924, 1003], 'show_cmd': 3, 'title': 'Cloudflare - Google Chrome', 'z_order': 0, 'zoomed': True}]}
	# @used-by :meth:`ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	def build_launch_args(self, *, chrome_exe: Path, user_data_dir: Path, profile_name: str, debug_port: int=9222, shortcut_dir: Path | None=None) -> list[str]:
		return ['--disable-features=ExtensionManifestV2Unsupported,ExtensionManifestV2Disabled', f'--profile-directory={profile_name}', f'--remote-debugging-port={debug_port}', f'--user-data-dir={user_data_dir}']
	# @used-by :meth:`ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	def capture(self, user_data_dir: Path, *, debug_port: int | None=9222) -> dict:
		_ = debug_port
		self.calls.append(('capture', str(user_data_dir)))
		return dict(self.snapshot)
	# @used-by :meth:`ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	def graceful_exit(self, snapshot: dict, *, user_data_dir: Path | None=None, timeout: float=30.0) -> dict:
		_ = (user_data_dir, timeout)
		self.calls.append(('graceful_exit', len(snapshot.get('windows') or [])))
		return {'exited': self.exit_ok, 'method': 'uia_app_menu_exit' if self.exit_ok else 'timeout'}
	# @used-by :meth:`ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	def launch_detached(self, chrome_exe: Path, launch_args: list[str]) -> dict:
		self.calls.append(('launch_detached', list(launch_args)))
		return {'launched': True, 'method': 'wmi_win32_process', 'pid': 34660 + len(self.calls)}
	# @used-by :meth:`ChromeWorkspaceRestarterTests.test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement()`
	def restore_placement(self, snapshot: dict, *, user_data_dir: Path, timeout: float=30.0) -> dict:
		self.calls.append(('restore_placement', len(snapshot.get('windows') or [])))
		return {'after_window_count': 1, 'before_window_count': 1, 'repaired_windows': [{'hwnd': 202, 'target_rect': [0, 0, 1200, 800], 'title': 'Cloudflare - Google Chrome', 'to_show_cmd': 3}], 'zoomed_after': 1}
class ChromeWorkspaceRestarterTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_cli_registers_chrome_restart_and_check_mode_is_read_only(self) -> None:
		from Df.Harness.Text.Browser.ChromeWindowSnapshot import ChromeWindowSnapshot
		from Df.Harness.Text.Browser.Win32ChromeAdapter import Win32ChromeAdapter
		from Df.Harness.lib.cli_registry_handlers import dfh_exec_chrome_restart
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			chrome = Path(td) / 'chrome.exe'
			chrome.write_text('bin', encoding='utf-8')
			args = SimpleNamespace(command='chrome-restart', check=True, install_ext=False, user_data_dir=udd, chrome=chrome, profile=['Default'], shortcut_dir=Path(td), verify_anchor=False, timeout=5.0)
			with mock.patch.object(Win32ChromeAdapter, 'list_chrome_processes', return_value=[]), mock.patch.object(Win32ChromeAdapter, 'read_shortcut_rows', return_value=[]), mock.patch.object(ChromeWindowSnapshot, '_ChromeWindowSnapshot__is_cdp_active', return_value=False):
				handled, payload, code = execute_registered(args)
				direct = dfh_exec_chrome_restart(args)
		self.assertTrue(handled)
		self.assertEqual(0, code)
		self.assertTrue(payload['valid'])
		self.assertTrue(payload['check'])
		self.assertEqual(payload['target_profiles'], direct['target_profiles'])
		self.assertEqual(['Default'], payload['target_profiles'])
		self.assertIn('--remote-debugging-port=9222', payload['launch_plan']['Default'])
	# @used-by :mod:`unittest`
	# @uses :meth:`_FakeWindowAdapter.build_launch_args()`
	# @uses :meth:`_FakeWindowAdapter.capture()`
	# @uses :meth:`_FakeWindowAdapter.graceful_exit()`
	# @uses :meth:`_FakeWindowAdapter.launch_detached()`
	# @uses :meth:`_FakeWindowAdapter.restore_placement()`
	def test_02_restart_full_lifecycle_preserves_profiles_debug_port_and_placement(self) -> None:
		from Df.Harness.Text.Browser.ChromeWorkspaceRestarter import ChromeWorkspaceRestarter
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 9').mkdir(parents=True)
			chrome = Path(td) / 'chrome.exe'
			chrome.write_text('bin', encoding='utf-8')
			adapter = _FakeWindowAdapter()
			events: list[str] = []
			running_seq = iter([True, False, False])
			restarter = ChromeWorkspaceRestarter(
				user_data_dir=udd,
				chrome_exe=chrome,
				window_adapter=adapter,
				is_running_fn=lambda: next(running_seq, False),
				install_ext_fn=lambda profiles: (events.append('install:' + ','.join(profiles)), {'installed': {p: [] for p in profiles}, 'valid': True})[1],
				anchor_check_fn=lambda: (events.append('anchor'), {'endpoint': 'http://127.0.0.1:9222', 'issues': [], 'valid': True})[1],
				sleep_fn=lambda _s: None
			)
			res = restarter.restart(check=False, install_ext=True, verify_anchor=True, timeout=5.0)
		self.assertTrue(res['valid'])
		self.assertEqual(['Default', 'Profile 9'], res['target_profiles'])
		self.assertEqual(['capture', 'graceful_exit', 'launch_detached', 'launch_detached', 'restore_placement'], [c[0] for c in adapter.calls])
		self.assertIn('--remote-debugging-port=9222', adapter.calls[2][1])
		self.assertIn('--profile-directory=Profile 9', adapter.calls[3][1])
		self.assertEqual(['install:Default,Profile 9', 'anchor'], events)
		self.assertEqual(1, len(res['placement']['repaired_windows']))
		self.assertTrue(res['anchor']['valid'])
	# @used-by :mod:`unittest`
	def test_03_restart_fails_closed_when_graceful_exit_or_lock_drain_fails(self) -> None:
		from Df.Harness.Text.Browser.ChromeWorkspaceRestarter import ChromeWorkspaceRestarter
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			chrome = Path(td) / 'chrome.exe'
			chrome.write_text('bin', encoding='utf-8')
			adapter = _FakeWindowAdapter(exit_ok=False)
			res_exit = ChromeWorkspaceRestarter(user_data_dir=udd, chrome_exe=chrome, window_adapter=adapter, is_running_fn=lambda: True, sleep_fn=lambda _s: None).restart(check=False, install_ext=True, verify_anchor=False, timeout=0.05)
			self.assertFalse(res_exit['valid'])
			self.assertIn('graceful exit', res_exit['error'].lower())
			self.assertEqual(['capture', 'graceful_exit'], [c[0] for c in adapter.calls])
			adapter_lock = _FakeWindowAdapter(exit_ok=True)
			res_lock = ChromeWorkspaceRestarter(user_data_dir=udd, chrome_exe=chrome, window_adapter=adapter_lock, is_running_fn=lambda: True, sleep_fn=lambda _s: None).restart(check=False, install_ext=False, verify_anchor=False, timeout=0.01)
			self.assertFalse(res_lock['valid'])
			self.assertIn('lockfile', res_lock['error'].lower())
			self.assertEqual(['capture', 'graceful_exit'], [c[0] for c in adapter_lock.calls])
			adapter_err = _FakeWindowAdapter(exit_ok=True)
			err_seq = iter([True, False, False])
			res_err = ChromeWorkspaceRestarter(user_data_dir=udd, chrome_exe=chrome, window_adapter=adapter_err, is_running_fn=lambda: next(err_seq, False), install_ext_fn=lambda _p: (_ for _ in ()).throw(RuntimeError('pipe boom')), sleep_fn=lambda _s: None).restart(check=False, install_ext=True, verify_anchor=False, timeout=0.05)
			self.assertFalse(res_err['valid'])
			self.assertIn('pipe boom', res_err['error'])
			adapter_post = _FakeWindowAdapter(exit_ok=True)
			post_seq = iter([True, False, False, True, True, True])
			res_post = ChromeWorkspaceRestarter(user_data_dir=udd, chrome_exe=chrome, window_adapter=adapter_post, is_running_fn=lambda: next(post_seq, True), install_ext_fn=lambda p: {'installed': {x: [] for x in p}, 'valid': True}, sleep_fn=lambda _s: None).restart(check=False, install_ext=True, verify_anchor=False, timeout=0.01)
			self.assertFalse(res_post['valid'])
			self.assertIn('after chrome-install-ext', res_post['error'].lower())
	# @used-by :mod:`unittest`
	def test_04_window_snapshot_matches_titles_and_repairs_monitor_and_zoom_drift(self) -> None:
		from Df.Harness.Text.Browser.ChromeWindowSnapshot import ChromeWindowSnapshot
		before = [
			{'hwnd': 1, 'minimized': False, 'normal_rect': [100, 50, 1400, 900], 'rect': [-4, -4, 1924, 1003], 'show_cmd': 3, 'title': 'Cloudflare - Google Chrome', 'z_order': 0, 'zoomed': True},
			{'hwnd': 2, 'minimized': False, 'normal_rect': [2000, 40, 3200, 900], 'rect': [1916, -4, 3844, 1003], 'show_cmd': 3, 'title': 'Issues - Google Chrome', 'z_order': 1, 'zoomed': True},
			{'hwnd': 3, 'minimized': True, 'normal_rect': [-1800, 80, -400, 900], 'rect': [-32000, -32000, -31840, -31972], 'show_cmd': 2, 'title': 'Docs - Google Chrome', 'z_order': 2, 'zoomed': False}
		]
		after = [
			{'hwnd': 10, 'minimized': False, 'normal_rect': [-1800, 120, -597, 1023], 'rect': [-1800, 120, -597, 1023], 'show_cmd': 1, 'title': 'Cloudflare - Google Chrome', 'z_order': 0, 'zoomed': False},
			{'hwnd': 20, 'minimized': False, 'normal_rect': [2000, 40, 3200, 900], 'rect': [1916, -4, 3844, 1003], 'show_cmd': 3, 'title': 'Issues - Google Chrome', 'z_order': 1, 'zoomed': True},
			{'hwnd': 30, 'minimized': False, 'normal_rect': [10, 10, 810, 610], 'rect': [10, 10, 810, 610], 'show_cmd': 1, 'title': 'Docs - Google Chrome', 'z_order': 2, 'zoomed': False}
		]
		repairs = ChromeWindowSnapshot.compute_placement_repairs(before, after)
		self.assertEqual([10, 30], [item['hwnd'] for item in repairs])
		self.assertEqual([100, 50, 1400, 900], repairs[0]['target_rect'])
		self.assertEqual(3, repairs[0]['to_show_cmd'])
		self.assertEqual([-1800, 80, -400, 900], repairs[1]['target_rect'])
		self.assertEqual(7, repairs[1]['to_show_cmd'])
	# @used-by :mod:`unittest`
	def test_05_launch_args_enforce_remote_debugging_port_and_profile_directory(self) -> None:
		from Df.Harness.Text.Browser.ChromeWindowSnapshot import ChromeWindowSnapshot
		udd = Path('C:/ChromeU')
		merged = ChromeWindowSnapshot.normalize_launch_args(['--disable-features=ExtensionManifestV2Unsupported', '--profile-directory=Default', '--user-data-dir=C:/ChromeU'], user_data_dir=udd, profile_name='Default', debug_port=9222)
		self.assertIn('--disable-features=ExtensionManifestV2Unsupported', merged)
		self.assertIn('--remote-debugging-port=9222', merged)
		self.assertEqual(1, sum((1 for a in merged if a.startswith('--remote-debugging-port='))))
		existing = ChromeWindowSnapshot.normalize_launch_args(['--remote-debugging-port=9222', '--profile-directory=Profile 2', '--user-data-dir=C:/ChromeU'], user_data_dir=udd, profile_name='Profile 2', debug_port=9222)
		self.assertEqual(1, sum((1 for a in existing if a.startswith('--remote-debugging-port='))))
		self.assertIn('--profile-directory=Profile 2', existing)
	# @used-by :mod:`unittest`
	def test_06_extension_installer_waits_for_lockfile_drain_between_profiles(self) -> None:
		from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			(udd / 'Default').mkdir(parents=True)
			(udd / 'Profile 2').mkdir(parents=True)
			chrome = Path(td) / 'chrome.exe'
			chrome.write_text('bin', encoding='utf-8')
			inst = ChromeExtensionInstaller(user_data_dir=udd, chrome_exe=chrome, profiles=['Default', 'Profile 2'])
			checks = iter([False, True, False])
			installed: list[str] = []
			inst.is_chrome_running = lambda: next(checks, False)
			inst._ChromeExtensionInstaller__install_for_profile = lambda prof, _exts: (installed.append(prof), [{'extension_id': 'ext1', 'path': 'p'}])[1]
			res = inst.install(check=False)
			self.assertTrue(res['valid'])
			self.assertEqual(['Default', 'Profile 2'], installed)
			inst_stuck = ChromeExtensionInstaller(user_data_dir=udd, chrome_exe=chrome, profiles=['Default', 'Profile 2'])
			self.assertFalse(hasattr(ChromeExtensionInstaller, 'LOCK_DRAIN_SECONDS'))
			inst_stuck.LOCK_DRAIN_SECONDS = 0.01
			stuck_checks = iter([False, True, True, True, True])
			inst_stuck.is_chrome_running = lambda: next(stuck_checks, True)
			inst_stuck._ChromeExtensionInstaller__install_for_profile = lambda _prof, _exts: [{'extension_id': 'ext1', 'path': 'p'}]
			res_stuck = inst_stuck.install(check=False)
		self.assertFalse(res_stuck['valid'])
		self.assertIn('lockfile', res_stuck['error'].lower())
	# @used-by :mod:`unittest`
	def test_07_pid_and_shortcut_scoping_respects_user_data_dir_and_default_lnk(self) -> None:
		from Df.Harness.Text.Browser.ChromeWindowSnapshot import ChromeWindowSnapshot
		rows = [
			{'cmd': '"C:\\chrome.exe" --user-data-dir="C:\\ChromeU"', 'pid': 10, 'ppid': 1},
			{'cmd': '"C:\\chrome.exe" --type=renderer', 'pid': 11, 'ppid': 10},
			{'cmd': '"C:\\chrome.exe" --user-data-dir="C:\\OtherU"', 'pid': 20, 'ppid': 1},
			{'cmd': '"C:\\chrome.exe" --type=gpu-process', 'pid': 21, 'ppid': 20}
		]
		self.assertEqual([10, 11], ChromeWindowSnapshot.filter_pids_for_user_data_dir(rows, Path('C:/ChromeU')))
		self.assertEqual([20, 21], ChromeWindowSnapshot.filter_pids_for_user_data_dir(rows, Path('C:/OtherU')))
		sc_rows = [
			{'args': '--disable-features=MV2 --remote-debugging-port=9222'},
			{'args': '--profile-directory "Profile 2" --disable-features=MV2'}
		]
		self.assertEqual(['--disable-features=MV2', '--remote-debugging-port=9222'], ChromeWindowSnapshot.select_shortcut_tokens(sc_rows, 'Default'))
		self.assertEqual(['--profile-directory', 'Profile 2', '--disable-features=MV2'], ChromeWindowSnapshot.select_shortcut_tokens(sc_rows, 'Profile 2'))
	# @used-by :mod:`unittest`
	def test_08_cdp_verification_rejects_ws_path_or_user_data_dir_mismatch(self) -> None:
		from Df.Harness.Text.Browser import ChromeWindowSnapshot as mod
		from Df.Harness.Text.Browser.ChromeWindowSnapshot import ChromeWindowSnapshot
		snap = ChromeWindowSnapshot(os_adapter=SimpleNamespace(close_via_uia=lambda _h: False, list_chrome_processes=lambda: []))
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			other = Path(td) / 'other'
			udd.mkdir()
			other.mkdir()
			fake_mux = nullcontext(SimpleNamespace(send=lambda _m, _p: {'arguments': [f'--user-data-dir={other}']}))
			with mock.patch.object(mod, 'dfh_discover_cdp_browser', return_value=({}, [], 'ws://127.0.0.1:9222/devtools/browser/live-id')), mock.patch.object(mod, 'CdpSession', return_value=fake_mux):
				self.assertIsNone(snap._ChromeWindowSnapshot__verify_cdp_browser('http://127.0.0.1:9222', '/devtools/browser/stale-id', udd))
				self.assertIsNone(snap._ChromeWindowSnapshot__verify_cdp_browser('http://127.0.0.1:9222', '/devtools/browser/live-id', udd))
			ok_mux = nullcontext(SimpleNamespace(send=lambda _m, _p: {'arguments': [f'--user-data-dir={udd}']}))
			with mock.patch.object(mod, 'dfh_discover_cdp_browser', return_value=({}, [], 'ws://127.0.0.1:9222/devtools/browser/live-id')), mock.patch.object(mod, 'CdpSession', return_value=ok_mux):
				self.assertEqual('ws://127.0.0.1:9222/devtools/browser/live-id', snap._ChromeWindowSnapshot__verify_cdp_browser('http://127.0.0.1:9222', '/devtools/browser/live-id', udd))
			res_unavail = snap.graceful_exit({'cdp_active': False, 'windows': []}, user_data_dir=udd, timeout=0.05)
		self.assertFalse(res_unavail['exited'])
		self.assertEqual('unavailable', res_unavail['method'])
	# @used-by :mod:`unittest`
	def test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore(self) -> None:
		from Df.Harness.Text.Browser import ChromeWindowSnapshot as mod
		from Df.Harness.Text.Browser.ChromeWindowSnapshot import ChromeWindowSnapshot
		from Df.Harness.Text.Browser.Win32ChromeAdapter import Win32ChromeAdapter
		with tempfile.TemporaryDirectory() as td:
			udd = Path(td) / 'udd'
			udd.mkdir()
			(udd / 'DevToolsActivePort').write_text('9222\n/devtools/browser/live-id\n', encoding='utf-8')
			w_before = {'flags': 2, 'hwnd': 1, 'minimized': False, 'normal_rect': [0, 0, 800, 600], 'rect': [0, 0, 1920, 1080], 'show_cmd': 3, 'title': 'Tab - Google Chrome', 'z_order': 0, 'zoomed': True}
			w_drift = {**w_before, 'hwnd': 2, 'rect': [-1920, 0, 0, 1080], 'show_cmd': 1, 'zoomed': False}
			calls: list[str] = []
			enum_seq = iter([[w_before], [w_drift], [w_drift], [w_before]])
			fake_os = SimpleNamespace(apply_repair=lambda r: (calls.append('repair:' + str(r['hwnd'])), True)[1], close_via_uia=lambda _h: False, enum_windows=lambda _p: next(enum_seq, [w_before]), launch_detached=lambda _c, a: {'launched': True, 'method': 'wmi', 'pid': 99, 'args': a}, list_chrome_processes=lambda: [{'cmd': f'"chrome.exe" --user-data-dir="{udd}"', 'pid': 55, 'ppid': 1}], read_shortcut_rows=lambda _d: [])
			snap = ChromeWindowSnapshot(os_adapter=fake_os)
			ok_mux = nullcontext(SimpleNamespace(send=lambda m, _p: (calls.append(m), {'arguments': [f'--user-data-dir={udd}']})[1]))
			with mock.patch.object(mod, 'dfh_discover_cdp_browser', return_value=({}, [], 'ws://127.0.0.1:9222/devtools/browser/live-id')), mock.patch.object(mod, 'CdpSession', return_value=ok_mux), mock.patch.object(mod.time, 'sleep', return_value=None), mock.patch.object(mod.time, 'monotonic', side_effect=[0.0, 0.0, 0.1, 0.2, 2.0, 2.1, 2.2, 5.0]):
				cap = snap.capture(udd)
				args = snap.build_launch_args(chrome_exe=Path(td) / 'chrome.exe', user_data_dir=udd, profile_name='Default', shortcut_dir=None)
				launched = snap.launch_detached(Path(td) / 'chrome.exe', args)
				restored = snap.restore_placement(cap, user_data_dir=udd, timeout=2.0)
				fake_os.list_chrome_processes = lambda: []
				exited = snap.graceful_exit(cap, user_data_dir=udd, timeout=1.0)
			u32 = SimpleNamespace(GetClassNameW=lambda _h, b, _n: (setattr(b, 'value', 'Chrome_WidgetWin_1'), 18)[1], GetWindowTextLengthW=lambda _h: 5, GetWindowTextW=lambda _h, b, _n: (setattr(b, 'value', 'Title'), 5)[1], GetWindowRect=lambda _h, _r: 1, GetWindowPlacement=lambda _h, _w: 1, IsIconic=lambda _h: 0, IsZoomed=lambda _h: 1)
			is_widget = Win32ChromeAdapter._Win32ChromeAdapter__is_chrome_widget(u32, 7)
			row = Win32ChromeAdapter._Win32ChromeAdapter__read_window_row(u32, 7, 0)
		self.assertTrue(cap['cdp_active'])
		self.assertTrue(launched['launched'])
		self.assertEqual(1, len(restored['repaired_windows']))
		self.assertTrue(exited['exited'])
		self.assertIn('Browser.close', calls)
		self.assertTrue(is_widget)
		self.assertEqual('Title', row['title'])
	# @used-by :mod:`unittest`
	def test_10_win32_chrome_adapter_executes_pwsh_and_win32_placement_safely(self) -> None:
		from Df.Harness.Text.Browser import Win32ChromeAdapter as wmod
		from Df.Harness.Text.Browser.Win32ChromeAdapter import Win32ChromeAdapter
		ad = Win32ChromeAdapter(pwsh_exe='pwsh.exe')
		fake_u32 = mock.MagicMock()
		fake_u32.GetWindowPlacement.return_value = 1
		fake_u32.SetWindowPlacement.return_value = 1
		with tempfile.TemporaryDirectory() as td:
			with mock.patch.object(wmod.ctypes, 'WinDLL', return_value=fake_u32), mock.patch.object(wmod.subprocess, 'run', side_effect=[SimpleNamespace(returncode=0, stdout=''), SimpleNamespace(returncode=0, stdout='{"launched": true, "pid": 42}'), SimpleNamespace(returncode=0, stdout='[{"pid": 10, "ppid": 1, "cmd": "c"}]'), SimpleNamespace(returncode=0, stdout='[{"args": "--remote-debugging-port=9222"}]')]):
				repaired = Win32ChromeAdapter.apply_repair({'flags': 2, 'hwnd': 7, 'target_rect': [0, 0, 800, 600], 'to_show_cmd': 3})
				uia_ok = ad.close_via_uia(7)
				launched = ad.launch_detached(Path(td) / 'chrome.exe', ['--remote-debugging-port=9222'])
				procs = ad.list_chrome_processes()
				shortcuts = ad.read_shortcut_rows(Path(td))
		self.assertTrue(repaired)
		self.assertTrue(uia_ok)
		self.assertEqual(42, launched['pid'])
		self.assertEqual(1, len(procs))
		self.assertEqual(1, len(shortcuts))
if '__main__' == __name__:
	unittest.main()