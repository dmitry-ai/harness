# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
SHIM_DIR = SCRIPTS / 'shim'
GIT_EXE = SHIM_DIR / 'git.exe'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Git.WorktreeLockFinder import WorktreeLockFinder
from Df.Harness.lib.path_resolve import dfh_load_registry, dfh_tool_list, dfh_tool_path
# 2026-12-08 "Replace git.cmd shim with native executable launcher and migrate WorktreeLockFinder to pwsh": https://github.com/dmitry-ai/harness/issues/620
# @used-by :mod:`unittest`
# @used-by pytest
class NativeGitShimAndPwshLockFinderTests(unittest.TestCase):
	# @used-by :meth:`NativeGitShimAndPwshLockFinderTests.test_05_worktree_lock_finder_invokes_pwsh_never_legacy_powershell()`
	# @used-by :meth:`NativeGitShimAndPwshLockFinderTests.test_06_worktree_lock_finder_uses_pwsh_candidates_and_handles_missing_pwsh()`
	@staticmethod
	def __make_runner(captured: list[list[str]], stdout_text: str):
		return lambda cmd, *a, **kw: (captured.append(list(cmd)), SimpleNamespace(returncode=0, stdout=stdout_text))[1]
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_01_native_git_exe_replaces_git_cmd(self) -> None:
		self.assertTrue(GIT_EXE.is_file(), f'Expected compiled native shim at {GIT_EXE}')
		self.assertTrue((SHIM_DIR / 'git_shim_launcher.cs').is_file())
		self.assertFalse((SHIM_DIR / 'git.cmd').exists(), 'Legacy git.cmd must be removed')
		size = GIT_EXE.stat().st_size
		self.assertGreater(size, 0)
		self.assertLess(size, 65536)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_02_git_exe_preserves_version_and_tricky_argv(self) -> None:
		ver = subprocess.run([str(GIT_EXE), '--version'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
		self.assertEqual(0, ver.returncode, ver.stderr or ver.stdout)
		self.assertIn('git version ', ver.stdout.lower())
		tricky = ['a&b|c<d>e^f', 'say "hello" & world | ok', 'trailing space\\', 'deep\\\\"quote\\', '', 'col1\tcol2']
		code = 'import json, os, sys; print(json.dumps({"argv": sys.argv[2:], "locks": os.environ.get("GIT_OPTIONAL_LOCKS")}))'
		env = {**os.environ, 'HARNESS_PYTHON': sys.executable, 'UPWORK_REAL_GIT': sys.executable}
		proc = subprocess.run([str(GIT_EXE), '-c', code, '--', *tricky], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr or proc.stdout)
		payload = json.loads(proc.stdout.strip())
		self.assertEqual('0', payload['locks'])
		self.assertEqual(tricky, payload['argv'])
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_03_git_exe_roundtrips_special_chars_with_real_git_and_shells(self) -> None:
		tricky_msg = 'fix & harden | "quoted" <tag> ^1 trailing\\'
		with tempfile.TemporaryDirectory() as td:
			cfg = Path(td) / 'sample.cfg'
			set_p = subprocess.run([str(GIT_EXE), 'config', '--file', str(cfg), 'test.msg', tricky_msg], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
			self.assertEqual(0, set_p.returncode, set_p.stderr or set_p.stdout)
			get_p = subprocess.run([str(GIT_EXE), 'config', '--file', str(cfg), '--get', 'test.msg'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
			self.assertEqual(0, get_p.returncode, get_p.stderr or get_p.stdout)
			self.assertEqual(tricky_msg, get_p.stdout.rstrip('\r\n'))
		bash = Path('C:/tools/cygwin/bin/bash.exe')
		if bash.is_file():
			bp = subprocess.run([str(bash), '-c', f'"{GIT_EXE.as_posix()}" --version'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
			self.assertEqual(0, bp.returncode, bp.stderr or bp.stdout)
			self.assertIn('git version ', bp.stdout.lower())
		pwsh = dfh_tool_path('pwsh', registry=dfh_load_registry(WT_ROOT / 'paths.json'))
		if pwsh.is_file():
			pp = subprocess.run([str(pwsh), '-NoProfile', '-Command', f"& '{GIT_EXE}' --version"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
			self.assertEqual(0, pp.returncode, pp.stderr or pp.stdout)
			self.assertIn('git version ', pp.stdout.lower())
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_04_paths_json_resolves_pwsh_and_candidates(self) -> None:
		reg = dfh_load_registry(WT_ROOT / 'paths.json')
		self.assertIn('PWSH_EXE', reg.resolved_variables)
		# 2026-12-17 "Codify PowerShell 5.1 prohibition in shared rules and enforce addon parity": https://github.com/dmitry-ai/harness/issues/778
		self.assertTrue(reg.resolved_variables['PWSH_EXE'].endswith('/PowerShell/7/pwsh.exe'))
		self.assertEqual(Path(reg.resolved_variables['PWSH_EXE']), dfh_tool_path('pwsh', registry=reg))
		cands = dfh_tool_list('pwsh_candidates', registry=reg)
		self.assertGreaterEqual(len(cands), 2)
		self.assertEqual(reg.resolved_variables['PWSH_EXE'], cands[0])
		self.assertTrue(cands[1].endswith('/Microsoft/WindowsApps/pwsh.exe'))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_05_worktree_lock_finder_invokes_pwsh_never_legacy_powershell(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			row = json.dumps({'ProcessId': 888888, 'Name': 'python.exe', 'CommandLine': f'python {root}'})
			captured: list[list[str]] = []
			with patch('Df.Harness.Git.WorktreeLockFinder.df_is_windows', return_value=True), patch('Df.Harness.Git.WorktreeLockFinder.subprocess.run', side_effect=self.__make_runner(captured, row)):
				holders = WorktreeLockFinder(root).find()
			self.assertEqual(888888, holders[0]['pid'])
			self.assertEqual(1, len(captured))
			exe_name = Path(captured[0][0]).name.lower()
			self.assertIn(exe_name, ('pwsh', 'pwsh.exe'))
			self.assertNotIn('powershell', exe_name)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_06_worktree_lock_finder_uses_pwsh_candidates_and_handles_missing_pwsh(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			fake_pwsh = root / 'pwsh.exe'
			fake_pwsh.write_bytes(b'MZ')
			row = json.dumps({'ProcessId': 777777, 'Name': 'node.exe', 'CommandLine': f'node {root}'})
			captured: list[list[str]] = []
			with patch('Df.Harness.Git.WorktreeLockFinder.df_is_windows', return_value=True), patch('Df.Harness.Git.WorktreeLockFinder.shutil.which', return_value=None), patch('Df.Harness.lib.path_resolve.dfh_tool_list', return_value=[str(fake_pwsh)]), patch('Df.Harness.Git.WorktreeLockFinder.subprocess.run', side_effect=self.__make_runner(captured, row)):
				holders = WorktreeLockFinder(root).find()
			self.assertEqual(777777, holders[0]['pid'])
			self.assertEqual(str(fake_pwsh), captured[0][0])
			with patch('Df.Harness.Git.WorktreeLockFinder.df_is_windows', return_value=True), patch('Df.Harness.Git.WorktreeLockFinder.shutil.which', return_value=None), patch('Df.Harness.lib.path_resolve.dfh_tool_list', return_value=[]), patch('Df.Harness.Git.WorktreeLockFinder.subprocess.run', side_effect=FileNotFoundError('pwsh')):
				self.assertEqual([], WorktreeLockFinder(root).find())
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_07_git_shim_forwards_std_fds_with_create_no_window(self) -> None:
		seen: list[dict] = []
		fake_run = lambda cmd, **kw: (seen.append(kw), SimpleNamespace(returncode=0))[1]
		with patch('Df.Harness.Cli.GitShim.is_agent_git_context', return_value=True), patch('Df.Harness.Cli.GitShim.cleanup_stale_credential_locks'), patch('Df.Harness.Cli.GitShim.subprocess.run', side_effect=fake_run), patch('sys.stdout', io.StringIO()):
			self.assertEqual(0, GitShim(['--version'], mode='main').run())
		self.assertEqual(1, len(seen))
		if seen[0].get('creationflags'):
			self.assertIn('stdout', seen[0])
			self.assertIn('stderr', seen[0])
			self.assertIn('stdin', seen[0])
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_08_cygwin_case_distinct_env_and_reentry_guard(self) -> None:
		bash = Path('C:/tools/cygwin/bin/bash.exe')
		if bash.is_file():
			bp = subprocess.run([str(bash), '-c', f'export foo=1 FOO=2; "{GIT_EXE.as_posix()}" --version'], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
			self.assertEqual(0, bp.returncode, bp.stderr or bp.stdout)
			self.assertIn('git version ', bp.stdout.lower())
		reentry = subprocess.run([str(GIT_EXE), '--version'], env={**os.environ, 'HARNESS_GIT_SHIM_DEPTH': '4'}, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
		self.assertEqual(2, reentry.returncode)
		self.assertIn('Recursive git shim invocation', reentry.stderr)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_09_resolve_system_git_excludes_worktree_shim_and_cwd(self) -> None:
		with patch.dict(os.environ, {'PATH': str(SHIM_DIR) + os.pathsep + os.environ.get('PATH', ''), 'UPWORK_REAL_GIT': ''}, clear=False):
			resolved = Path(GitShim([], mode='resolve_git', script_dir=SCRIPTS).run()).resolve()
			self.assertNotEqual(SHIM_DIR.resolve(), resolved.parent)
			old_cwd = os.getcwd()
			try:
				os.chdir(SHIM_DIR)
				resolved_cwd = Path(GitShim([], mode='resolve_git', script_dir=SCRIPTS).run()).resolve()
			finally:
				os.chdir(old_cwd)
			self.assertNotEqual(SHIM_DIR.resolve(), resolved_cwd.parent)
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_10_worktree_lock_finder_lazy_imports_path_resolve(self) -> None:
		probe = 'import sys; sys.path.insert(0, r"' + str(SCRIPTS) + '"); import Df.Harness.Git.WorktreeLockFinder; print("Df.Harness.lib.path_resolve" in sys.modules)'
		proc = subprocess.run([sys.executable, '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr or proc.stdout)
		self.assertEqual('False', proc.stdout.strip())
	# 2026-12-25 "Isolate git shim test subprocess cwd from host Harness turns directory": https://github.com/dmitry-ai/harness/issues/918
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_11_git_exe_commit_gate_and_nested_repo_gate_work_with_shim_on_path(self) -> None:
		from Df.Harness.Git.RepoGate import RepoGate
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			env = {**os.environ, 'PATH': str(SHIM_DIR) + os.pathsep + os.environ.get('PATH', ''), 'HARNESS_PYTHON': sys.executable}
			for key in ('ANTIGRAVITY_AGENT', 'CODEX_THREAD_ID', 'HARNESS_GIT_SHIM_DEPTH', 'OPENCODE_SESSION_ID', 'UPWORK_REAL_GIT'):
				env.pop(key, None)
			for args in (['init', '-b', 'main'], ['config', 'user.email', 'test@example.com'], ['config', 'user.name', 'Test']):
				p = subprocess.run([str(GIT_EXE), '-C', str(repo), *args], cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
				self.assertEqual(0, p.returncode, p.stderr or p.stdout)
			(repo / 'bad.py').write_text('# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk\ndef broken(:\n', encoding='utf-8')
			add_p = subprocess.run([str(GIT_EXE), '-C', str(repo), 'add', 'bad.py'], cwd=repo, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
			self.assertEqual(0, add_p.returncode, add_p.stderr or add_p.stdout)
			with patch.dict(os.environ, {**env, 'HARNESS_GIT_SHIM_DEPTH': '1'}, clear=True):
				self.assertEqual(['bad.py'], RepoGate(repo).staged_paths())
			commit_env = {**env, 'ANTIGRAVITY_AGENT': '1'}
			blocked = subprocess.run([str(GIT_EXE), '-C', str(repo), 'commit', '-m', 'https://github.com/dmitry-ai/harness/issues/620'], cwd=repo, env=commit_env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
			self.assertNotEqual(0, blocked.returncode, 'Broken staged Python file must be blocked by commit gate through git.exe')
			self.assertNotIn('Recursive git shim invocation', blocked.stderr)
			self.assertIn('bad.py', blocked.stderr)
			_, child_env = GitShim(['--version'], mode='prepare').run()
			with patch.dict(os.environ, {'HARNESS_GIT_SHIM_DEPTH': '2'}, clear=False):
				_, preserved_env = GitShim(['--version'], mode='prepare').run()
			self.assertEqual('2', preserved_env.get('HARNESS_GIT_SHIM_DEPTH'))
			self.assertEqual('0', child_env.get('GIT_OPTIONAL_LOCKS'))
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_12_resolve_system_git_handles_quoted_path_and_rejects_shim_override(self) -> None:
		real_git = Path(GitShim([], mode='resolve_git', script_dir=SCRIPTS).run()).resolve()
		with patch.dict(os.environ, {'PATH': f'"{real_git.parent}"', 'UPWORK_REAL_GIT': ''}, clear=False), patch('Df.Harness.Cli.GitShim.dfh_tool_list', return_value=[]):
			found = Path(GitShim([], mode='resolve_git', script_dir=SCRIPTS).run()).resolve()
		self.assertEqual(real_git, found)
		with patch.dict(os.environ, {'UPWORK_REAL_GIT': str(GIT_EXE)}, clear=False):
			with self.assertRaises(ValueError):
				GitShim([], mode='resolve_git', script_dir=SCRIPTS).run()
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_13_runtime_import_does_not_prepend_shim_dir_to_path(self) -> None:
		clean_parts = [e for e in os.environ.get('PATH', '').split(os.pathsep) if 'shim' != Path(e.strip().strip('"')).name.lower()]
		env = {**os.environ, 'PATH': os.pathsep.join(clean_parts)}
		env.pop('GIT_OPTIONAL_LOCKS', None)
		probe = 'import json, os, sys; sys.path.insert(0, r"' + str(SCRIPTS) + '"); import agent_tools.runtime; print(json.dumps({"path": os.environ.get("PATH", ""), "locks": os.environ.get("GIT_OPTIONAL_LOCKS")}))'
		proc = subprocess.run([sys.executable, '-c', probe], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=20, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr or proc.stdout)
		data = json.loads(proc.stdout.strip())
		self.assertEqual('0', data['locks'])
		self.assertNotIn(str(SHIM_DIR.resolve()).lower(), data['path'].lower())
		self.assertFalse(any(('shim' == Path(e.strip().strip('"')).name.lower() for e in data['path'].split(os.pathsep) if e.strip())))
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_14_canary_probe_succeeds_even_with_shim_dir_on_path(self) -> None:
		from Df.Harness.Runtime.CanaryProbe import CanaryProbe
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		from Df.Harness.lib.snapshot_canary_ops import dfh_is_parallel_worker_env
		with patch.dict(os.environ, {'PATH': str(SHIM_DIR) + os.pathsep + os.environ.get('PATH', ''), 'ANTIGRAVITY_AGENT': '1'}, clear=False):
			ok, detail = CanaryProbe(WT_ROOT, enforce_wall_clock=not dfh_is_parallel_worker_env()).run()
		self.assertTrue(ok, detail)
	# 2026-12-08 "Remove runtime.py PATH shim side-effect and isolate CanaryProbe temp-repo git from shim": https://github.com/dmitry-ai/harness/issues/627
	# @used-by :mod:`unittest`
	# @used-by pytest
	def test_15_system_git_resolver_and_canary_probe_from_shim_cwd(self) -> None:
		from Df.Core.Git.SystemGitResolver import SystemGitResolver
		from Df.Harness.Runtime.CanaryProbe import CanaryProbe
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		from Df.Harness.lib.snapshot_canary_ops import CANARY_PROBE, LARGE_CANARY_PROBE, dfh_is_parallel_worker_env
		self.assertNotIn("os.environ['PATH']", CANARY_PROBE)
		self.assertNotIn("os.environ['PATH']", LARGE_CANARY_PROBE)
		old_cwd = os.getcwd()
		try:
			os.chdir(SHIM_DIR)
			with patch.dict(os.environ, {'PATH': str(SHIM_DIR) + os.pathsep + os.environ.get('PATH', ''), 'ANTIGRAVITY_AGENT': '1'}, clear=False):
				resolved = SystemGitResolver.resolve()
				self.assertIsNotNone(resolved)
				self.assertNotEqual(SHIM_DIR.resolve(), Path(str(resolved)).resolve().parent)
				with patch.dict(os.environ, {'PATH': str(SHIM_DIR)}, clear=False):
					self.assertEqual(str(Path(str(resolved)).resolve()), SystemGitResolver.resolve(candidates=[str(GIT_EXE), str(resolved)]))
				ok, detail = CanaryProbe(WT_ROOT, enforce_wall_clock=not dfh_is_parallel_worker_env()).run()
		finally:
			os.chdir(old_cwd)
		self.assertTrue(ok, detail)
if '__main__' == __name__:
	unittest.main()