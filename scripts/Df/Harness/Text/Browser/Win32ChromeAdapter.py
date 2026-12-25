# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
from __future__ import annotations
from ctypes import wintypes
from pathlib import Path
from typing import Any
from Df.Harness.TestRunner.ProcessTree import ProcessTree
from agent_tools.path_registry import load_registry
import ctypes
import json
import os
import shutil
import subprocess
class Win32ChromeAdapter:
	class __WindowPlacement(ctypes.Structure):
		_fields_ = [('length', wintypes.UINT), ('flags', wintypes.UINT), ('showCmd', wintypes.UINT), ('ptMinPosition', wintypes.POINT), ('ptMaxPosition', wintypes.POINT), ('rcNormalPosition', wintypes.RECT)]
	GW_OWNER = 4
	SW_MAXIMIZE = 3
	SW_SHOWNORMAL = 1
	_PIDS_SCRIPT = (
		"$rows = @(Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" -ErrorAction SilentlyContinue | "
		"ForEach-Object { @{ cmd = [string]$_.CommandLine; pid = [int]$_.ProcessId; ppid = [int]$_.ParentProcessId } })\n"
		'@($rows) | ConvertTo-Json -Compress\n'
	)
	_SHORTCUT_READ_SCRIPT = (
		'$ws = New-Object -ComObject WScript.Shell\n'
		'$dir = $env:HARNESS_SHORTCUT_DIR\n'
		'$out = @()\n'
		'if ($dir -and (Test-Path $dir)) {\n'
		"  foreach ($f in Get-ChildItem -Path $dir -Filter '*.lnk' -File -ErrorAction SilentlyContinue) {\n"
		'    try {\n'
		'      $sc = $ws.CreateShortcut($f.FullName)\n'
		"      if ($sc.TargetPath -match 'chrome\\.exe$') { $out += @{ args = [string]$sc.Arguments; path = $f.FullName; target = [string]$sc.TargetPath } }\n"
		'    } catch {}\n'
		'  }\n'
		'}\n'
		'@($out) | ConvertTo-Json -Compress\n'
	)
	_UIA_EXIT_SCRIPT = (
		'Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes\n'
		'$root = [System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]$env:HARNESS_CHROME_HWND)\n'
		'if (-not $root) { exit 2 }\n'
		'$pidCond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $root.Current.ProcessId)\n'
		'$bt = [System.Windows.Automation.ControlType]::Button\n'
		'$btn = $null\n'
		"foreach ($nm in @('Chrome', 'Customize and control Google Chrome')) {\n"
		'  $cond = New-Object System.Windows.Automation.AndCondition(\n'
		'    (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, $bt)),\n'
		'    (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, $nm)))\n'
		'  $btn = $root.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)\n'
		'  if ($btn) { break }\n'
		'}\n'
		'if (-not $btn) { exit 3 }\n'
		'$btn.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand()\n'
		'Start-Sleep -Milliseconds 500\n'
		'$mt = [System.Windows.Automation.ControlType]::MenuItem\n'
		'$exitCond = New-Object System.Windows.Automation.AndCondition(\n'
		'  $pidCond,\n'
		'  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, $mt)),\n'
		"  (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, 'Exit')))\n"
		'$item = [System.Windows.Automation.AutomationElement]::RootElement.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $exitCond)\n'
		'if (-not $item) { exit 4 }\n'
		'$item.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()\n'
	)
	_WMI_LAUNCH_SCRIPT = (
		'$res = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $env:HARNESS_CHROME_CMD }\n'
		'@{ launched = (0 -eq $res.ReturnValue); pid = [int]$res.ProcessId; return_value = [int]$res.ReturnValue } | ConvertTo-Json -Compress\n'
	)
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__init__()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_10_win32_chrome_adapter_executes_pwsh_and_win32_placement_safely()`
	def __init__(self, *, pwsh_exe: Path | str | None=None) -> None:
		self.__pwsh = str(pwsh_exe) if None is not pwsh_exe else self.__resolve_pwsh()
	# @used-by :meth:`Win32ChromeAdapter.enum_windows()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	@staticmethod
	def __is_chrome_widget(u32: Any, hwnd: int) -> bool:
		buf = ctypes.create_unicode_buffer(64)
		return 0 < int(u32.GetClassNameW(hwnd, buf, 64)) and 'Chrome_WidgetWin_1' == buf.value
	# @used-by :meth:`Win32ChromeAdapter.enum_windows()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_09_snapshot_and_win32_adapter_helpers_cover_cdp_launch_and_restore()`
	@classmethod
	def __read_window_row(cls, u32: Any, hwnd: int, z_order: int) -> dict | None:
		n = int(u32.GetWindowTextLengthW(hwnd))
		r: dict | None = None
		if 0 < n:
			buf = ctypes.create_unicode_buffer(n + 1)
			u32.GetWindowTextW(hwnd, buf, n + 1)
			title = buf.value.strip()
			if title:
				rc, wp = (wintypes.RECT(), cls.__WindowPlacement())
				wp.length = ctypes.sizeof(cls.__WindowPlacement)
				u32.GetWindowRect(hwnd, ctypes.byref(rc))
				u32.GetWindowPlacement(hwnd, ctypes.byref(wp))
				nr = wp.rcNormalPosition
				r = {'flags': int(wp.flags), 'hwnd': int(hwnd), 'minimized': bool(u32.IsIconic(hwnd)), 'normal_rect': [int(nr.left), int(nr.top), int(nr.right), int(nr.bottom)], 'rect': [int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)], 'show_cmd': int(wp.showCmd), 'title': title, 'z_order': int(z_order), 'zoomed': bool(u32.IsZoomed(hwnd))}
		return r
	# @used-by :meth:`Win32ChromeAdapter.__init__()`
	@staticmethod
	def __resolve_pwsh() -> str | None:
		cand = Path(load_registry().expand('${PWSH_EXE}'))
		return str(cand) if cand.is_file() else shutil.which('pwsh')
	# @used-by :meth:`Win32ChromeAdapter.__run_pwsh_json()`
	# @used-by :meth:`Win32ChromeAdapter.close_via_uia()`
	def __run_pwsh(self, script: str, extra_env: dict[str, str], timeout: float) -> subprocess.CompletedProcess | None:
		env = {**os.environ, **extra_env}
		try:
			r: subprocess.CompletedProcess | None = subprocess.run([str(self.__pwsh), '-NoProfile', '-NonInteractive', '-Command', script], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=timeout, env=env, **ProcessTree.normal_popen_kwargs())
		except (OSError, subprocess.TimeoutExpired):
			r = None
		return r
	# @used-by :meth:`Win32ChromeAdapter.launch_detached()`
	# @used-by :meth:`Win32ChromeAdapter.list_chrome_processes()`
	# @used-by :meth:`Win32ChromeAdapter.read_shortcut_rows()`
	def __run_pwsh_json(self, script: str, extra_env: dict[str, str], timeout: float) -> Any:
		proc = self.__run_pwsh(script, extra_env, timeout)
		r: Any = None
		if None is not proc and 0 == proc.returncode and proc.stdout.strip():
			try:
				r = json.loads(proc.stdout.strip())
			except ValueError:
				r = None
		return r
	# @used-by :meth:`Win32ChromeAdapter.apply_repair()`
	# @used-by :meth:`Win32ChromeAdapter.enum_windows()`
	@classmethod
	def __user32(cls) -> Any:
		u32 = ctypes.WinDLL('user32', use_last_error=True)
		wp_ptr = ctypes.POINTER(cls.__WindowPlacement)
		u32.GetClassNameW.argtypes, u32.GetClassNameW.restype = ((wintypes.HWND, wintypes.LPWSTR, ctypes.c_int), ctypes.c_int)
		u32.GetWindow.argtypes, u32.GetWindow.restype = ((wintypes.HWND, wintypes.UINT), wintypes.HWND)
		u32.GetWindowPlacement.argtypes, u32.GetWindowPlacement.restype = ((wintypes.HWND, wp_ptr), wintypes.BOOL)
		u32.GetWindowRect.argtypes, u32.GetWindowRect.restype = ((wintypes.HWND, ctypes.POINTER(wintypes.RECT)), wintypes.BOOL)
		u32.GetWindowTextLengthW.argtypes, u32.GetWindowTextLengthW.restype = ((wintypes.HWND,), ctypes.c_int)
		u32.GetWindowTextW.argtypes, u32.GetWindowTextW.restype = ((wintypes.HWND, wintypes.LPWSTR, ctypes.c_int), ctypes.c_int)
		u32.GetWindowThreadProcessId.argtypes, u32.GetWindowThreadProcessId.restype = ((wintypes.HWND, ctypes.POINTER(wintypes.DWORD)), wintypes.DWORD)
		u32.IsIconic.argtypes, u32.IsIconic.restype = ((wintypes.HWND,), wintypes.BOOL)
		u32.IsWindowVisible.argtypes, u32.IsWindowVisible.restype = ((wintypes.HWND,), wintypes.BOOL)
		u32.IsZoomed.argtypes, u32.IsZoomed.restype = ((wintypes.HWND,), wintypes.BOOL)
		u32.SetWindowPlacement.argtypes, u32.SetWindowPlacement.restype = ((wintypes.HWND, wp_ptr), wintypes.BOOL)
		return u32
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.restore_placement()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_10_win32_chrome_adapter_executes_pwsh_and_win32_placement_safely()`
	@classmethod
	def apply_repair(cls, repair: dict) -> bool:
		r = False
		if 'nt' == os.name:
			u32 = cls.__user32()
			hwnd = wintypes.HWND(int(repair['hwnd']))
			wp = cls.__WindowPlacement()
			wp.length = ctypes.sizeof(cls.__WindowPlacement)
			if u32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
				left, top, right, bottom = [int(v) for v in repair['target_rect']]
				to_cmd = int(repair['to_show_cmd'])
				wp.flags = int(repair.get('flags') or 0)
				wp.ptMaxPosition = wintypes.POINT(-1, -1)
				wp.rcNormalPosition = wintypes.RECT(left, top, right, bottom)
				if cls.SW_MAXIMIZE == to_cmd:
					wp.showCmd = cls.SW_SHOWNORMAL
					u32.SetWindowPlacement(hwnd, ctypes.byref(wp))
				wp.showCmd = to_cmd
				r = bool(u32.SetWindowPlacement(hwnd, ctypes.byref(wp)))
		return r
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.graceful_exit()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_10_win32_chrome_adapter_executes_pwsh_and_win32_placement_safely()`
	def close_via_uia(self, hwnd: int) -> bool:
		r = False
		if 'nt' == os.name and self.__pwsh and 0 < hwnd:
			proc = self.__run_pwsh(self._UIA_EXIT_SCRIPT, {'HARNESS_CHROME_HWND': str(hwnd)}, 15.0)
			r = None is not proc and 0 == proc.returncode
		return r
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__wait_windows_stabilized()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.capture()`
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.restore_placement()`
	@classmethod
	def enum_windows(cls, pids: set[int]) -> list[dict]:
		rows: list[dict] = []
		if 'nt' == os.name and pids:
			u32 = cls.__user32()
			proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
			# @used-by :meth:`Win32ChromeAdapter.enum_windows()`
			def _cb(hwnd: int, _lp: int) -> bool:
				if u32.IsWindowVisible(hwnd) and (not u32.GetWindow(hwnd, cls.GW_OWNER)):
					wpid = wintypes.DWORD(0)
					u32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
					if int(wpid.value) in pids and cls.__is_chrome_widget(u32, hwnd):
						row = cls.__read_window_row(u32, hwnd, len(rows))
						if None is not row:
							rows.append(row)
				return True
			u32.EnumWindows(proc_t(_cb), 0)
		return rows
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.launch_detached()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_10_win32_chrome_adapter_executes_pwsh_and_win32_placement_safely()`
	def launch_detached(self, chrome_exe: Path, launch_args: list[str]) -> dict:
		r: dict = {'launched': False, 'method': 'wmi_win32_process', 'pid': 0}
		if 'nt' == os.name and self.__pwsh:
			cmd = subprocess.list2cmdline([str(chrome_exe), *launch_args])
			data = self.__run_pwsh_json(self._WMI_LAUNCH_SCRIPT, {'HARNESS_CHROME_CMD': cmd}, 15.0)
			if isinstance(data, dict):
				r = {'launched': bool(data.get('launched')), 'method': 'wmi_win32_process', 'pid': int(data.get('pid') or 0)}
		return r
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__chrome_pids()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_10_win32_chrome_adapter_executes_pwsh_and_win32_placement_safely()`
	def list_chrome_processes(self) -> list[dict]:
		r: list[dict] = []
		if 'nt' == os.name and self.__pwsh:
			parsed = self.__run_pwsh_json(self._PIDS_SCRIPT, {}, 10.0)
			r = [parsed] if isinstance(parsed, dict) else (list(parsed) if isinstance(parsed, list) else [])
		return r
	# @used-by :meth:`Df.Harness.Text.Browser.ChromeWindowSnapshot.ChromeWindowSnapshot.__read_shortcut_args()`
	# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_10_win32_chrome_adapter_executes_pwsh_and_win32_placement_safely()`
	def read_shortcut_rows(self, shortcut_dir: Path) -> list[dict]:
		r: list[dict] = []
		if 'nt' == os.name and self.__pwsh and shortcut_dir.is_dir():
			parsed = self.__run_pwsh_json(self._SHORTCUT_READ_SCRIPT, {'HARNESS_SHORTCUT_DIR': str(shortcut_dir)}, 10.0)
			r = [parsed] if isinstance(parsed, dict) else (list(parsed) if isinstance(parsed, list) else [])
		return r