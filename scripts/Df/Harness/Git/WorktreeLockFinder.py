# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_posix
from Df.Core.lib.state import df_is_windows
import json
import os
import shutil
import subprocess
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-30
# "Extract WorktreeLockFinder inline PowerShell query into find_win32_processes.ps1":
# https://github.com/dmitry-ai/harness/issues/1382
_PS_PROC_SCRIPT = (Path(__file__).resolve().parent / 'Ps/find_win32_processes.ps1').resolve()
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class WorktreeLockFinder:
	# @used-by :func:`agent_tools.worktree_guard.find_worktree_lock_holders()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRemovalGuard.WorktreeRemovalGuard.__find_holders()`
	# @used-by tests/161–180/176.py::T176::t9
	def __init__(self, wt_path: Path, *, process_rows: list[dict[str, Any]] | None=None) -> None:
		self.__wt_path = Path(wt_path).resolve()
		self.__process_rows = process_rows
	# @used-by :meth:`WorktreeLockFinder.find()`
	def __parse_row(self, row: dict[str, Any], target_posix: str, target_win: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(row, dict):
			raw_pid = row.get('ProcessId') if None is not row.get('ProcessId') else row.get('pid')
			cmd = str(row.get('CommandLine') or row.get('command_line') or '').strip()
			if None is not raw_pid and cmd:
				try:
					pid = int(raw_pid)
				except (TypeError, ValueError):
					pid = 0
				if 0 < pid and os.getpid() != pid and (target_posix in self.__norm_posix(cmd) or target_win in cmd.casefold()):
					name = str(row.get('Name') or row.get('name') or 'unknown').strip()
					r = {'pid': pid, 'name': name, 'command_line': cmd[:300]}
		return r
	# @used-by :func:`agent_tools.worktree_guard.find_worktree_lock_holders()`
	# @used-by :meth:`Df.Harness.Git.WorktreeRemovalGuard.WorktreeRemovalGuard.__find_holders()`
	# @used-by tests/161–180/176.py::T176::t9
	def find(self) -> list[dict[str, Any]]:
		rows = self.__process_rows if None is not self.__process_rows else self.__query_win32()
		target_posix = self.__norm_posix(self.__wt_path)
		target_win = str(self.__wt_path).casefold().rstrip('\\')
		found: list[dict[str, Any]] = []
		seen: set[int] = set()
		for row in rows:
			item = self.__parse_row(row, target_posix, target_win)
			if None is not item and item['pid'] not in seen:
				seen.add(item['pid'])
				found.append(item)
		return found
	# @used-by :meth:`WorktreeLockFinder.__parse_row()`
	# @used-by :meth:`WorktreeLockFinder.find()`
	@staticmethod
	def __norm_posix(value: str | Path) -> str:
		return df_path_posix(value or '').casefold().rstrip('/')
	# @used-by :meth:`WorktreeLockFinder.find()`
	@staticmethod
	def __query_win32() -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		if df_is_windows():
			try:
				# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
				# 2026-12-30
				# "Extract WorktreeLockFinder inline PowerShell query into find_win32_processes.ps1":
				# https://github.com/dmitry-ai/harness/issues/1382
				proc = subprocess.run([WorktreeLockFinder.__resolve_pwsh(), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(_PS_PROC_SCRIPT)], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=15, check=False, creationflags=_NO_WINDOW)
			except (OSError, subprocess.SubprocessError):
				proc = None
			if None is not proc and 0 == proc.returncode and proc.stdout.strip():
				try:
					parsed = json.loads(proc.stdout)
				except ValueError:
					parsed = []
				r = [parsed] if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else [])
		return r
	# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
	# @used-by :meth:`WorktreeLockFinder.__query_win32()`
	@staticmethod
	def __resolve_pwsh() -> str:
		found = shutil.which('pwsh')
		if found:
			r = found
		else:
			try:
				from Df.Harness.lib.path_resolve import dfh_tool_list
				cands = dfh_tool_list('pwsh_candidates')
			except (KeyError, OSError, TypeError, ValueError):
				cands = []
			r = next((str(Path(cand)) for cand in cands if Path(cand).is_file()), 'pwsh')
		return r
