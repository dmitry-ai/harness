# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
from __future__ import annotations
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Text.Browser.CdpSession import CdpSession
from Df.Harness.Text.Browser.Win32ChromeAdapter import Win32ChromeAdapter
from Df.Harness.lib.browser import dfh_discover_cdp_browser, dfh_http_json
from agent_tools.path_registry import load_registry
from agent_tools.runtime import settings
import json
import time
class ChromeWindowSnapshot:
	DEFAULT_DEBUG_PORT = 9222
	RECT_TOLERANCE_PX = 16
	SW_MAXIMIZE = 3
	SW_SHOWMINNOACTIVE = 7
	SW_SHOWNORMAL = 1
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__init__()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_08_cdp_verification_rejects_ws_path_or_user_data_dir_mismatch()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	def __init__(self, *, config: dict | None=None, pwsh_exe: Path | str | None=None, os_adapter: Any=None) -> None:
		self.__config = settings() if None is config else config
		self.__os = Win32ChromeAdapter(pwsh_exe=pwsh_exe) if None is os_adapter else os_adapter
	# @used-by :meth:`ChromeWindowSnapshot.capture()`
	def __cdp_endpoint(self, user_data_dir: Path, debug_port: int | None) -> tuple[str | None, str | None]:
		dap = user_data_dir / 'DevToolsActivePort'
		r: tuple[str | None, str | None] = (None, None)
		if dap.is_file():
			lines = [ln.strip() for ln in dap.read_text(encoding='utf-8', errors='replace').splitlines() if ln.strip()]
			if lines and lines[0].isdigit():
				ws_path = lines[1] if 1 < len(lines) and lines[1].startswith('/devtools/browser/') else None
				r = (f'http://127.0.0.1:{int(lines[0])}', ws_path)
		elif None is not debug_port and self.__is_primary_udd(user_data_dir):
			r = (f'http://127.0.0.1:{int(debug_port)}', None)
		return r
	# @used-by :meth:`ChromeWindowSnapshot.__wait_windows_stabilized()`
	# @used-by :meth:`ChromeWindowSnapshot.capture()`
	# @used-by :meth:`ChromeWindowSnapshot.graceful_exit()`
	# @used-by :meth:`ChromeWindowSnapshot.restore_placement()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.list_chrome_processes()`
	def __chrome_pids(self, user_data_dir: Path) -> list[int]:
		return self.filter_pids_for_user_data_dir(self.__os.list_chrome_processes(), user_data_dir)
	# @used-by :meth:`ChromeWindowSnapshot.graceful_exit()`
	def __close_via_cdp(self, endpoint: str | None, expected_ws_path: str | None, user_data_dir: Path) -> bool:
		r = False
		bws = self.__verify_cdp_browser(endpoint, expected_ws_path, user_data_dir)
		if bws:
			try:
				with CdpSession(bws, self.__config) as mux:
					if self.__cmdline_matches_udd(mux, user_data_dir):
						mux.send('Browser.close', {})
						r = True
			except (OSError, RuntimeError, ValueError):
				r = False
		return r
	# @used-by :meth:`ChromeWindowSnapshot.__close_via_cdp()`
	# @used-by :meth:`ChromeWindowSnapshot.__verify_cdp_browser()`
	@classmethod
	def __cmdline_matches_udd(cls, mux: Any, user_data_dir: Path) -> bool:
		res = mux.send('Browser.getBrowserCommandLine', {})
		args = [str(a) for a in ((res or {}).get('arguments') or [])] if isinstance(res, dict) else []
		udd = cls.__extract_flag(args, '--user-data-dir')
		return None is not udd and str(Path(udd).resolve()).casefold() == str(user_data_dir.resolve()).casefold()
	# @used-by :meth:`ChromeWindowSnapshot.__read_shortcut_args()`
	@staticmethod
	def __default_shortcut_dir() -> Path | None:
		home = Path.home()
		cands = (home / 'OneDrive' / 'Desktop', home / 'Desktop')
		return next((p for p in cands if p.is_dir()), None)
	# @used-by :meth:`ChromeWindowSnapshot.__cmdline_matches_udd()`
	# @used-by :meth:`ChromeWindowSnapshot.filter_pids_for_user_data_dir()`
	# @used-by :meth:`ChromeWindowSnapshot.select_shortcut_tokens()`
	@staticmethod
	def __extract_flag(toks: list[str], flag: str) -> str | None:
		pref = f'{flag}='
		r: str | None = None
		for idx, tok in enumerate(toks):
			if tok.startswith(pref):
				r = tok[len(pref):].strip('"')
				break
			if tok == flag and idx + 1 < len(toks):
				r = toks[idx + 1].strip('"')
				break
		return r
	# @used-by :meth:`ChromeWindowSnapshot.capture()`
	def __is_cdp_active(self, endpoint: str | None, expected_ws_path: str | None, user_data_dir: Path) -> bool:
		return None is not self.__verify_cdp_browser(endpoint, expected_ws_path, user_data_dir)
	# @used-by :meth:`ChromeWindowSnapshot.__cdp_endpoint()`
	def __is_primary_udd(self, user_data_dir: Path) -> bool:
		browser = (self.__config.get('text') or {}).get('browser') or {}
		sid = str(browser.get('primary_session_id') or 'chrome-default')
		prof = ((browser.get('sessions') or {}).get(sid) or {}).get('profile') or {}
		raw = prof.get('path') or load_registry().expand('${CHROME_PROFILE_DIR}')
		return str(Path(raw).resolve()).casefold() == str(user_data_dir.resolve()).casefold()
	# @used-by :meth:`ChromeWindowSnapshot.compute_placement_repairs()`
	@classmethod
	def __needs_repair(cls, before: dict, after: dict) -> bool:
		b_norm = list(before.get('normal_rect') or [0, 0, 0, 0])
		a_norm = list(after.get('normal_rect') or [0, 0, 0, 0])
		b_rect = list(before.get('rect') or b_norm)
		a_rect = list(after.get('rect') or a_norm)
		norm_drift = any((cls.RECT_TOLERANCE_PX < abs(int(x) - int(y)) for x, y in zip(b_norm, a_norm)))
		rect_drift = any((cls.RECT_TOLERANCE_PX < abs(int(x) - int(y)) for x, y in zip(b_rect, a_rect)))
		flags_drift = int(before.get('flags') or 0) != int(after.get('flags') or 0)
		return bool(before.get('zoomed')) != bool(after.get('zoomed')) or bool(before.get('minimized')) != bool(after.get('minimized')) or norm_drift or rect_drift or flags_drift
	# @used-by :meth:`ChromeWindowSnapshot.capture()`
	@staticmethod
	def __read_active_profiles(user_data_dir: Path) -> list[str]:
		ls = user_data_dir / 'Local State'
		r: list[str] = []
		if ls.is_file():
			try:
				data = json.loads(ls.read_text(encoding='utf-8'))
				raw = (data.get('profile') or {}).get('last_active_profiles') or []
				r = [str(p).strip() for p in raw if str(p).strip()]
			except (OSError, ValueError):
				r = []
		return r
	# @used-by :meth:`ChromeWindowSnapshot.build_launch_args()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.read_shortcut_rows()`
	def __read_shortcut_args(self, shortcut_dir: Path | None, profile_name: str) -> list[str]:
		eff_dir = shortcut_dir if None is not shortcut_dir else self.__default_shortcut_dir()
		return self.select_shortcut_tokens(self.__os.read_shortcut_rows(eff_dir), profile_name) if None is not eff_dir else []
	# @used-by :meth:`ChromeWindowSnapshot.__close_via_cdp()`
	# @used-by :meth:`ChromeWindowSnapshot.__is_cdp_active()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_08_cdp_verification_rejects_ws_path_or_user_data_dir_mismatch()`
	def __verify_cdp_browser(self, endpoint: str | None, expected_ws_path: str | None, user_data_dir: Path) -> str | None:
		r: str | None = None
		if endpoint:
			try:
				_, _, bws = dfh_discover_cdp_browser(endpoint, dfh_http_json)
				if None is expected_ws_path or urlsplit(bws).path == expected_ws_path:
					with CdpSession(bws, self.__config) as mux:
						if self.__cmdline_matches_udd(mux, user_data_dir):
							r = bws
			except (OSError, RuntimeError, ValueError):
				r = None
		return r
	# @used-by :meth:`ChromeWindowSnapshot.restore_placement()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.enum_windows()`
	def __wait_windows_stabilized(self, user_data_dir: Path, before_count: int, timeout: float) -> list[dict]:
		deadline = time.monotonic() + max(2.0, float(timeout))
		last_rows: list[dict] = []
		stable_since: float | None = None
		while time.monotonic() < deadline:
			rows = self.__os.enum_windows(set(self.__chrome_pids(user_data_dir)))
			if len(rows) == len(last_rows) and (0 < len(rows) or 0 == before_count):
				stable_since = time.monotonic() if None is stable_since else stable_since
				if (len(rows) >= before_count and 1.0 <= time.monotonic() - stable_since) or 2.5 <= time.monotonic() - stable_since:
					last_rows = rows
					break
			else:
				stable_since = None
				last_rows = rows
			time.sleep(0.25)
		return last_rows
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__restart_in_slot()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	def build_launch_args(self, *, chrome_exe: Path, user_data_dir: Path, profile_name: str, debug_port: int=DEFAULT_DEBUG_PORT, shortcut_dir: Path | None=None) -> list[str]:
		_ = chrome_exe
		raw = self.__read_shortcut_args(shortcut_dir, profile_name)
		return self.normalize_launch_args(raw, user_data_dir=user_data_dir, profile_name=profile_name, debug_port=debug_port)
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__restart_in_slot()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.enum_windows()`
	def capture(self, user_data_dir: Path, *, debug_port: int | None=DEFAULT_DEBUG_PORT) -> dict:
		pids = self.__chrome_pids(user_data_dir)
		ep, ws_path = self.__cdp_endpoint(user_data_dir, debug_port)
		cdp_ok = bool(pids) and self.__is_cdp_active(ep, ws_path, user_data_dir)
		return {'active_profiles': self.__read_active_profiles(user_data_dir), 'cdp_active': cdp_ok, 'cdp_endpoint': ep, 'cdp_ws_path': ws_path, 'pids': pids, 'user_data_dir': str(user_data_dir), 'windows': self.__os.enum_windows(set(pids))}
	# @used-by :meth:`ChromeWindowSnapshot.restore_placement()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_04_window_snapshot_matches_titles_and_repairs_monitor_and_zoom_drift()`
	@classmethod
	def compute_placement_repairs(cls, before_windows: list[dict], after_windows: list[dict]) -> list[dict]:
		pool = [dict(w) for w in before_windows]
		repairs: list[dict] = []
		for cur in after_windows:
			title = str(cur.get('title') or '').strip()
			idx = next((i for i, b in enumerate(pool) if str(b.get('title') or '').strip() == title), None)
			if None is not idx:
				prev = pool.pop(idx)
				if cls.__needs_repair(prev, cur):
					to_cmd = cls.SW_MAXIMIZE if prev.get('zoomed') else (cls.SW_SHOWMINNOACTIVE if prev.get('minimized') else cls.SW_SHOWNORMAL)
					repairs.append({'flags': int(prev.get('flags') or 0), 'hwnd': int(cur['hwnd']), 'target_rect': list(prev.get('normal_rect') or prev.get('rect') or [0, 0, 1200, 800]), 'title': title, 'to_show_cmd': to_cmd})
		return repairs
	# @used-by :meth:`ChromeWindowSnapshot.__chrome_pids()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_07_pid_and_shortcut_scoping_respects_user_data_dir_and_default_lnk()`
	@classmethod
	def filter_pids_for_user_data_dir(cls, rows: list[dict], user_data_dir: Path) -> list[int]:
		want = str(user_data_dir.resolve()).casefold()
		matched: set[int] = set()
		for row in rows:
			toks = [tok.value for tok in ShellLexer(str(row.get('cmd') or '')).tokenize() if 'word' == tok.kind]
			udd = cls.__extract_flag(toks, '--user-data-dir')
			if None is not udd and str(Path(udd).resolve()).casefold() == want:
				matched.add(int(row['pid']))
		changed = True
		while changed:
			changed = False
			for row in rows:
				pid = int(row.get('pid') or 0)
				if pid and pid not in matched and int(row.get('ppid') or 0) in matched:
					matched.add(pid)
					changed = True
		return sorted(matched)
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__execute_restart()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_08_cdp_verification_rejects_ws_path_or_user_data_dir_mismatch()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.close_via_uia()`
	def graceful_exit(self, snapshot: dict, *, user_data_dir: Path | None=None, timeout: float=30.0) -> dict:
		eff_udd = user_data_dir if None is not user_data_dir else Path(str(snapshot.get('user_data_dir') or '.'))
		method, triggered = ('none', False)
		if snapshot.get('cdp_active') and self.__close_via_cdp(snapshot.get('cdp_endpoint'), snapshot.get('cdp_ws_path'), eff_udd):
			method, triggered = ('cdp_browser_close', True)
		else:
			wins = sorted(snapshot.get('windows') or [], key=lambda w: (bool(w.get('minimized')), int(w.get('z_order') or 0)))
			for win in wins:
				if self.__os.close_via_uia(int(win['hwnd'])):
					method, triggered = ('uia_app_menu_exit', True)
					break
		deadline = time.monotonic() + max(1.0, float(timeout))
		exited = triggered and (not bool(self.__chrome_pids(eff_udd)))
		while triggered and (not exited) and time.monotonic() < deadline:
			time.sleep(0.25)
			exited = not bool(self.__chrome_pids(eff_udd))
		return {'exited': exited, 'method': method if triggered else 'unavailable'}
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__relaunch_and_verify()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.launch_detached()`
	def launch_detached(self, chrome_exe: Path, launch_args: list[str]) -> dict:
		return self.__os.launch_detached(chrome_exe, launch_args)
	# @used-by :meth:`ChromeWindowSnapshot.build_launch_args()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_05_launch_args_enforce_remote_debugging_port_and_profile_directory()`
	@staticmethod
	def normalize_launch_args(raw_args: list[str], *, user_data_dir: Path, profile_name: str, debug_port: int=DEFAULT_DEBUG_PORT) -> list[str]:
		drop_eq = ('--profile-directory=', '--remote-debugging-port=', '--user-data-dir=')
		drop_sp = {'--profile-directory', '--remote-debugging-port', '--user-data-dir'}
		kept: list[str] = []
		skip_next = False
		for raw in raw_args or []:
			tok = str(raw).strip()
			if skip_next:
				skip_next = False
			elif tok in drop_sp:
				skip_next = True
			elif tok and (not tok.startswith(drop_eq)):
				kept.append(tok)
		return [*kept, f'--profile-directory={profile_name}', f'--remote-debugging-port={int(debug_port)}', f'--user-data-dir={user_data_dir}']
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWorkspaceRestarter.ChromeWorkspaceRestarter.__relaunch_and_verify()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.apply_repair()`
	# @uses :meth:`Df.Harness.Text.Browser.Win32ChromeAdapter.Win32ChromeAdapter.enum_windows()`
	def restore_placement(self, snapshot: dict, *, user_data_dir: Path, timeout: float=30.0) -> dict:
		before = list(snapshot.get('windows') or [])
		after = self.__wait_windows_stabilized(user_data_dir, len(before), timeout)
		repairs = self.compute_placement_repairs(before, after)
		applied = [rep for rep in repairs if self.__os.apply_repair(rep)]
		if applied:
			time.sleep(0.35)
			after = self.__os.enum_windows(set(self.__chrome_pids(user_data_dir)))
		return {'after_window_count': len(after), 'before_window_count': len(before), 'repaired_windows': applied, 'zoomed_after': sum((1 for w in after if w.get('zoomed')))}
	# @used-by :meth:`ChromeWindowSnapshot.__read_shortcut_args()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_07_pid_and_shortcut_scoping_respects_user_data_dir_and_default_lnk()`
	@classmethod
	def select_shortcut_tokens(cls, rows: list[dict], profile_name: str) -> list[str]:
		target = profile_name.strip().casefold()
		fallback: list[str] = []
		r: list[str] = []
		for row in rows:
			toks = [tok.value for tok in ShellLexer(str(row.get('args') or '')).tokenize() if 'word' == tok.kind]
			prof = cls.__extract_flag(toks, '--profile-directory')
			if None is not prof and prof.strip().casefold() == target:
				r = toks
				break
			if None is prof and 'default' == target and (not fallback):
				fallback = toks
		return r if r else fallback