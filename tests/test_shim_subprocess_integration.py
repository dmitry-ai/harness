# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import os
import sys
import tempfile
import unittest
TESTS_DIR = Path(__file__).resolve().parent
WT_ROOT = TESTS_DIR.parent
PATHS_JSON = WT_ROOT / 'paths.json'
SCRIPTS = WT_ROOT / 'scripts'
SHIM_DIR = SCRIPTS / 'shim'
for _entry in (str(TESTS_DIR), str(SCRIPTS)):
	if _entry not in sys.path:
		sys.path.insert(0, _entry)
from Df.Harness.Git.RepoGate import RepoGate
from helpers.CygwinShellStrategy import CygwinShellStrategy
from helpers.PwshShellStrategy import PwshShellStrategy
from helpers.ShimSubprocessHarness import ShellStrategy, ShimSubprocessHarness
_ISSUE_URL = 'https://github.com/acme/demo/issues/626'
_TRICKY_PROSE = 'fix & harden | "quoted" \'single\' <tag> ^1 spaces'
# 2026-12-08 "Add ShimSubprocessHarness with Cygwin and pwsh E2E integration tests": https://github.com/dmitry-ai/harness/issues/626
class ShimSubprocessIntegrationTests(unittest.TestCase):
	# @used-by :meth:`ShimSubprocessIntegrationTests.test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells()`
	# @used-by :meth:`ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	@staticmethod
	def __strategies() -> tuple[ShellStrategy, ...]:
		return (CygwinShellStrategy(SHIM_DIR, paths_json=PATHS_JSON), PwshShellStrategy(SHIM_DIR, paths_json=PATHS_JSON))
	# @used-by :mod:`unittest`
	def test_01_strategies_never_invoke_legacy_windows_powershell(self) -> None:
		cygwin = CygwinShellStrategy(SHIM_DIR, paths_json=PATHS_JSON)
		pwsh = PwshShellStrategy(SHIM_DIR, paths_json=PATHS_JSON)
		self.assertTrue(cygwin.is_available(), f'Missing Cygwin bash at {cygwin.executable()}')
		self.assertTrue(pwsh.is_available(), f'Missing PowerShell 7 pwsh at {pwsh.executable()}')
		self.assertEqual('cygwin-bash', cygwin.name())
		self.assertEqual('pwsh', pwsh.name())
		self.assertEqual('bash.exe', cygwin.executable().name.lower())
		self.assertEqual('-c', cygwin.build_command(['status'])[1])
		self.assertIn(pwsh.executable().name.lower(), ('pwsh', 'pwsh.exe'))
		self.assertEqual(['-NoProfile', '-Command'], pwsh.build_command(['status'])[1:3])
		for strategy in (cygwin, pwsh):
			harness = ShimSubprocessHarness(strategy, scripts_dir=SCRIPTS)
			self.assertIs(strategy, harness.strategy())
			exe = strategy.executable()
			self.assertNotIn('powershell', exe.name.lower())
			cmd = strategy.build_command(['status'])
			self.assertEqual(str(exe), cmd[0])
			self.assertNotIn('powershell.exe', ' '.join(cmd).lower())
		with self.assertRaisesRegex(ValueError, 'Legacy Windows PowerShell 5.1 is prohibited'):
			PwshShellStrategy(SHIM_DIR, executable=Path('C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'))
	# @used-by :mod:`unittest`
	def test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells(self) -> None:
		rel = 'dir with spaces/note with spaces.txt'
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			for strategy in self.__strategies():
				harness = ShimSubprocessHarness(strategy, scripts_dir=SCRIPTS)
				repo = harness.create_untracked_repo(base / strategy.name(), folder_name='untracked repo with spaces')
				self.assertFalse(RepoGate(repo).is_issue_tracked())
				harness.stage_file(repo, rel, f'payload for {strategy.name()}\n')
				proc = harness.run_commit(repo, _TRICKY_PROSE, [rel])
				self.assertEqual(0, proc.returncode, f'{strategy.name()} failed: {proc.stderr or proc.stdout}')
				self.assertEqual(_TRICKY_PROSE, harness.last_commit_subject(repo))
	# @used-by :mod:`unittest`
	def test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			for strategy in self.__strategies():
				harness = ShimSubprocessHarness(strategy, scripts_dir=SCRIPTS)
				repo = harness.create_tracked_repo(base / strategy.name(), v2_layout='cygwin-bash' == strategy.name())
				self.assertTrue(RepoGate(repo).is_issue_tracked())
				harness.stage_file(repo, 'notes.txt', f'tracked update for {strategy.name()}\n')
				blocked = harness.run_commit(repo, _TRICKY_PROSE, ['notes.txt'])
				self.assertNotEqual(0, blocked.returncode, f'{strategy.name()} must reject prose in tracked repo')
				self.assertIn('EXEC-5', blocked.stderr)
				self.assertIn('GitHub Issue URL', blocked.stderr)
				self.assertEqual('seed commit', harness.last_commit_subject(repo))
				if 'cygwin-bash' == strategy.name():
					hook_blocked = harness.seed_git(repo, 'commit', '-m', 'direct prose bypass', '--', 'notes.txt', env_overrides={'ANTIGRAVITY_AGENT': '1'}, check=False)
					self.assertNotEqual(0, hook_blocked.returncode, 'commit-msg hook must reject prose')
					self.assertIn('commit-msg', hook_blocked.stderr)
					self.assertIn('GitHub Issue URL', hook_blocked.stderr)
				accepted = harness.run_commit(repo, _ISSUE_URL, ['notes.txt'])
				self.assertEqual(0, accepted.returncode, f'{strategy.name()} failed valid issue commit: {accepted.stderr or accepted.stdout}')
				self.assertEqual(_ISSUE_URL, harness.last_commit_subject(repo))
	# @used-by :mod:`unittest`
	def test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe(self) -> None:
		rel = 'dir with spaces/status check.txt'
		cygwin = CygwinShellStrategy(SHIM_DIR, paths_json=PATHS_JSON)
		harness = ShimSubprocessHarness(cygwin, scripts_dir=SCRIPTS)
		with tempfile.TemporaryDirectory() as td:
			repo = harness.create_untracked_repo(Path(td).resolve(), folder_name='cygdrive repo with spaces')
			harness.stage_file(repo, rel, 'cygwin probe\n')
			cyg_repo = CygwinShellStrategy.to_posix_path(repo)
			self.assertTrue(cyg_repo.startswith('/cygdrive/'), f'Expected /cygdrive/ path, got {cyg_repo}')
			status_p = harness.run_git(['-C', cyg_repo, 'status', '--short'], extra_exports={'FOO': '2', 'foo': '1'})
			self.assertEqual(0, status_p.returncode, status_p.stderr or status_p.stdout)
			self.assertIn(rel, status_p.stdout)
			commit_p = harness.run_commit(repo, _TRICKY_PROSE, [rel], extra_exports={'FOO': '2', 'foo': '1'})
			self.assertEqual(0, commit_p.returncode, commit_p.stderr or commit_p.stdout)
			self.assertEqual(_TRICKY_PROSE, harness.last_commit_subject(repo))
	# @used-by :mod:`unittest`
	def test_05_real_git_seeding_ignores_shim_on_path(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			with patch.dict(os.environ, {'PATH': str(SHIM_DIR) + os.pathsep + os.environ.get('PATH', ''), 'UPWORK_REAL_GIT': ''}, clear=False):
				harness = ShimSubprocessHarness(PwshShellStrategy(SHIM_DIR, paths_json=PATHS_JSON), scripts_dir=SCRIPTS)
				self.assertNotEqual(SHIM_DIR.resolve(), Path(harness.real_git()).resolve().parent)
				repo = harness.create_untracked_repo(Path(td).resolve(), folder_name='seeded under shim path', use_cache=False)
				self.assertEqual('seed commit', harness.last_commit_subject(repo))
if '__main__' == __name__:
	unittest.main()
