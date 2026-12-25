# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from Df.Harness.Cli.GitShim import GitShim
from Df.Harness.Git.RepoGate import RepoGate
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-08 "Add ShimSubprocessHarness with Cygwin and pwsh E2E integration tests": https://github.com/dmitry-ai/harness/issues/626
class ShellStrategy(ABC):
	# @used-by :meth:`ShimSubprocessHarness.strategy()`
	@abstractmethod
	def build_command(self, git_args: list[str] | tuple[str, ...], *, extra_exports: dict[str, str] | None=None) -> list[str]:
		raise NotImplementedError
	# @used-by :meth:`ShimSubprocessHarness.strategy()`
	@abstractmethod
	def executable(self) -> Path:
		raise NotImplementedError
	# @used-by :meth:`ShimSubprocessHarness.strategy()`
	@abstractmethod
	def is_available(self) -> bool:
		raise NotImplementedError
	# @used-by :meth:`ShimSubprocessHarness.strategy()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	@abstractmethod
	def name(self) -> str:
		raise NotImplementedError
	# @used-by :meth:`helpers.CygwinShellStrategy.CygwinShellStrategy.run_git()`
	# @used-by :meth:`helpers.PwshShellStrategy.PwshShellStrategy.run_git()`
	@staticmethod
	def prepare_env(shim_dir: Path, env_overrides: dict[str, str] | None=None) -> dict[str, str]:
		env = dict(os.environ)
		env['HARNESS_PYTHON'] = sys.executable
		env['PATH'] = str(Path(shim_dir).resolve()) + os.pathsep + env.get('PATH', '')
		env.pop('HARNESS_GIT_SHIM_DEPTH', None)
		env.pop('UPWORK_REAL_GIT', None)
		if None is not env_overrides:
			env.update(env_overrides)
		return env
	# @used-by :meth:`ShimSubprocessHarness.run_git()`
	@abstractmethod
	def run_git(self, git_args: list[str] | tuple[str, ...], *, cwd: Path | None=None, env_overrides: dict[str, str] | None=None, extra_exports: dict[str, str] | None=None, timeout: int=25) -> subprocess.CompletedProcess:
		raise NotImplementedError
	# @used-by :meth:`helpers.CygwinShellStrategy.CygwinShellStrategy.__resolve_bash()`
	# @used-by :meth:`helpers.PwshShellStrategy.PwshShellStrategy.__resolve_pwsh()`
	@staticmethod
	def validate_not_legacy_powershell(exe: Path) -> Path:
		if 'powershell' in exe.name.lower():
			raise ValueError(f'Legacy Windows PowerShell 5.1 is prohibited: {exe}')
		return exe
# 2026-12-08 "Add ShimSubprocessHarness with Cygwin and pwsh E2E integration tests": https://github.com/dmitry-ai/harness/issues/626
class ShimSubprocessHarness:
	__CACHE_DIRS: list[tempfile.TemporaryDirectory] = []
	__SEED_TEMPLATES: dict[str, Path] = {}
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_05_real_git_seeding_ignores_shim_on_path()`
	def __init__(self, strategy: ShellStrategy, *, scripts_dir: Path | None=None) -> None:
		self.__strategy = strategy
		self.__scripts_dir = (Path(__file__).resolve().parents[2] / 'scripts' if None is scripts_dir else Path(scripts_dir)).resolve()
		self.__real_git = self.__resolve_real_git()
	# @used-by :meth:`ShimSubprocessHarness.__seed_template()`
	@classmethod
	def __cleanup_templates(cls) -> None:
		cls.__SEED_TEMPLATES.clear()
		while cls.__CACHE_DIRS:
			td = cls.__CACHE_DIRS.pop()
			shutil.rmtree(td.name, ignore_errors=True)
	# @used-by :meth:`ShimSubprocessHarness.__init_seeded_repo()`
	# @used-by :meth:`ShimSubprocessHarness.__seed_template()`
	def __init_fresh_repo(self, repo: Path) -> Path:
		repo.mkdir(parents=True, exist_ok=True)
		self.seed_git(repo, 'init', '-b', 'main')
		cfg = repo / '.git/config'
		cfg.write_text(cfg.read_text(encoding='utf-8') + '[user]\n\temail = test@example.com\n\tname = Test User\n', encoding='utf-8')
		self.stage_file(repo, 'seed.txt', 'initial seed\n')
		self.seed_git(repo, '-c', 'core.hooksPath=', 'commit', '-m', 'seed commit', '--', 'seed.txt')
		hooks_dir = RepoGate(repo).ensure_hooks()
		assert (repo / '.git/config').is_file(), f'Seeded repo missing .git/config: {repo}'
		assert None is not hooks_dir, f'Failed to install Git hooks in {repo}'
		return repo.resolve()
	# @used-by :meth:`ShimSubprocessHarness.create_tracked_repo()`
	# @used-by :meth:`ShimSubprocessHarness.create_untracked_repo()`
	def __init_seeded_repo(self, repo: Path, *, origin_url: str | None=None, use_cache: bool=True) -> Path:
		if use_cache:
			shutil.copytree(self.__seed_template(), repo, dirs_exist_ok=True)
		else:
			self.__init_fresh_repo(repo)
		if None is not origin_url:
			cfg = repo / '.git/config'
			cfg.write_text(cfg.read_text(encoding='utf-8') + f'[remote "origin"]\n\turl = {origin_url}\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n', encoding='utf-8')
		assert (repo / '.git/config').is_file(), f'Seeded repo missing .git/config: {repo}'
		return repo.resolve()
	# @used-by :meth:`ShimSubprocessHarness.__init__()`
	def __resolve_real_git(self) -> str:
		r = str(GitShim([], mode='resolve_git', script_dir=self.__scripts_dir).run())
		assert Path(r).resolve().parent != (self.__scripts_dir / 'shim').resolve(), f'Real git resolved inside shim dir: {r}'
		return r
	# @used-by :meth:`ShimSubprocessHarness.__init_seeded_repo()`
	def __seed_template(self) -> Path:
		tmpl = ShimSubprocessHarness.__SEED_TEMPLATES.get(self.__real_git)
		if None is tmpl or (not tmpl.is_dir()):
			if not ShimSubprocessHarness.__CACHE_DIRS:
				ShimSubprocessHarness.__CACHE_DIRS.append(tempfile.TemporaryDirectory(prefix='harness-shim-tmpl-'))
				atexit.register(ShimSubprocessHarness.__cleanup_templates)
			tmpl = self.__init_fresh_repo(Path(ShimSubprocessHarness.__CACHE_DIRS[0].name).resolve() / f'seed-{len(ShimSubprocessHarness.__SEED_TEMPLATES)}')
			ShimSubprocessHarness.__SEED_TEMPLATES[self.__real_git] = tmpl
		return tmpl
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	def create_tracked_repo(self, base: Path, *, repo_slug: str='acme/demo', issue_number: int=626, v2_layout: bool=False) -> Path:
		proj = Path(base).resolve() / ('tracked_v2' if v2_layout else 'tracked_proj')
		if v2_layout:
			repo = proj / '\u2c0f/\u227b/\u2655/\u26ef'
		else:
			(proj / '_').mkdir(parents=True, exist_ok=True)
			repo = proj / 'code'
		ev_dir = proj / '\ua616/KB/Evidence/GitHub' / repo_slug.replace('/', '__')
		ev_dir.mkdir(parents=True, exist_ok=True)
		payload = {'issue': {'body': 'tracked fixture', 'number': issue_number, 'state': 'open'}}
		(ev_dir / f'issue-{issue_number}.json').write_text(json.dumps(payload, indent='\t'), encoding='utf-8')
		return self.__init_seeded_repo(repo, origin_url=f'https://github.com/{repo_slug}.git')
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_05_real_git_seeding_ignores_shim_on_path()`
	def create_untracked_repo(self, base: Path, *, folder_name: str='untracked repo with spaces', use_cache: bool=True) -> Path:
		return self.__init_seeded_repo(Path(base).resolve() / folder_name, use_cache=use_cache)
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_05_real_git_seeding_ignores_shim_on_path()`
	def last_commit_subject(self, repo: Path) -> str:
		return self.seed_git(repo, 'log', '-1', '--format=%s').stdout.rstrip('\r\n')
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_05_real_git_seeding_ignores_shim_on_path()`
	def real_git(self) -> str:
		return self.__real_git
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	def run_commit(self, repo: Path, message: str, paths: list[str] | tuple[str, ...], *, agent_context: bool=True, extra_exports: dict[str, str] | None=None) -> subprocess.CompletedProcess:
		overrides = {'ANTIGRAVITY_AGENT': '1'} if agent_context else {}
		return self.run_git(['commit', '-m', message, '--', *paths], cwd=repo, env_overrides=overrides, extra_exports=extra_exports)
	# @used-by :meth:`ShimSubprocessHarness.run_commit()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	# @uses :meth:`ShellStrategy.run_git()`
	# @uses :meth:`helpers.CygwinShellStrategy.CygwinShellStrategy.run_git()`
	# @uses :meth:`helpers.PwshShellStrategy.PwshShellStrategy.run_git()`
	def run_git(self, git_args: list[str] | tuple[str, ...], *, cwd: Path | None=None, env_overrides: dict[str, str] | None=None, extra_exports: dict[str, str] | None=None, timeout: int=25) -> subprocess.CompletedProcess:
		return self.__strategy.run_git(git_args, cwd=cwd, env_overrides=env_overrides, extra_exports=extra_exports, timeout=timeout)
	# @used-by :meth:`ShimSubprocessHarness.__init_fresh_repo()`
	# @used-by :meth:`ShimSubprocessHarness.last_commit_subject()`
	# @used-by :meth:`ShimSubprocessHarness.stage_file()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	def seed_git(self, repo: Path, *args: str, env_overrides: dict[str, str] | None=None, check: bool=True) -> subprocess.CompletedProcess:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0', **(env_overrides or {})}
		return subprocess.run([self.__real_git, '--no-optional-locks', '-C', str(repo), *args], env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20, check=check, creationflags=_NO_WINDOW)
	# @used-by :meth:`ShimSubprocessHarness.__init_fresh_repo()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_02_untracked_repo_accepts_metacharacter_prose_and_space_paths_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_03_tracked_repo_rejects_prose_and_accepts_issue_url_in_both_shells()`
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_04_cygwin_cygdrive_path_and_case_distinct_env_vars_roundtrip_through_git_exe()`
	def stage_file(self, repo: Path, rel_path: str, content: str) -> Path:
		target = Path(repo) / rel_path
		target.parent.mkdir(parents=True, exist_ok=True)
		target.write_text(content, encoding='utf-8')
		self.seed_git(repo, 'add', '--', rel_path)
		return target
	# @used-by :meth:`test_shim_subprocess_integration.ShimSubprocessIntegrationTests.test_01_strategies_never_invoke_legacy_windows_powershell()`
	# @uses :meth:`ShellStrategy.build_command()`
	# @uses :meth:`ShellStrategy.executable()`
	# @uses :meth:`ShellStrategy.is_available()`
	# @uses :meth:`ShellStrategy.name()`
	def strategy(self) -> ShellStrategy:
		return self.__strategy
