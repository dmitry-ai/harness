# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce dual-layer main-checkout Git mutation guard with lease-bound WorktreeMerger token":
# https://github.com/dmitry-ai/harness/issues/840
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_seed_harness_repo_with_worktree()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_03_spoofed_lease_token_rejected_while_worktree_merger_succeeds()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_07_f01_f05_f06_cleanup_daily_tag_empty_sha_and_push_validator()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_02_pretool_and_git_shim_block_primary_mutations_and_allow_worktree()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_03_spoofed_lease_token_rejected_while_worktree_merger_succeeds()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_05_f02_multi_flag_and_env_override_bypasses_blocked()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_06_f03_f04_local_push_forms_and_benign_token_mentions()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_07_f01_f05_f06_cleanup_daily_tag_empty_sha_and_push_validator()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_08_r2_f01_to_f04_windows_push_gitdir_chained_c_and_pwsh_env()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_09_27_mutating_subcommands_and_intra_command_cd_tracking()`
# @used-by :meth:`MainCheckoutGitMutationGuardTests.test_10_f01_to_f06_stash_symref_post_c_gitdir_push_and_cd_flags()`
def _seed_harness_repo_with_worktree(base: Path) -> tuple[Path, Path, str]:
	primary = base / 'primary/\u2c0f/\u227b/\u2655/\u26ef'
	(primary / 'rules').mkdir(parents=True)
	(primary / 'scripts').mkdir(parents=True)
	(primary / 'rules/00-scope.md').write_text('# Scope\n', encoding='utf-8')
	(primary / 'scripts/check_rules_and_server_gate.py').write_text('print("ok")\n', encoding='utf-8')
	(primary / 'scripts/harness.py').write_text('print("ok")\n', encoding='utf-8')
	(primary / 'paths.json').write_text('{}\n', encoding='utf-8')
	(primary / 'runtime.json').write_text('{}\n', encoding='utf-8')
	_git(primary, 'init', '-b', 'main')
	_git(primary, 'config', 'user.email', 'test@example.com')
	_git(primary, 'config', 'user.name', 'Test')
	_git(primary, 'add', '.')
	_git(primary, 'commit', '--no-verify', '-m', 'init')
	wt = base / 'wt-feat'
	_git(primary, 'worktree', 'add', '-b', 'task/feat', str(wt), 'main')
	(wt / 'scripts/extra.py').write_text('X = 1\n', encoding='utf-8')
	_git(wt, 'add', 'scripts/extra.py')
	_git(wt, 'commit', '--no-verify', '-m', 'https://github.com/dmitry-ai/harness/issues/840')
	feat_sha = _git(wt, 'rev-parse', 'HEAD')
	return (primary, wt, feat_sha)
class MainCheckoutGitMutationGuardTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_inspector_classifies_mutating_subcommands_token_injection_and_zero_git_imports(self) -> None:
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		muts = (
			['merge', 'task/feat'], ['rebase', 'main'], ['cherry-pick', 'abc123'], ['reset', '--hard', 'HEAD~1'],
			['pull', 'origin', 'main'], ['checkout', '-B', 'main'], ['checkout', 'main'], ['switch', '-C', 'main'],
			['branch', '-f', 'main'], ['branch', '-D', 'task/feat'], ['update-ref', 'refs/heads/main', 'HEAD'],
			['tag', '-f', '2026-12-23'], ['fetch', 'origin', 'foo:main'], ['fetch', 'origin', '+foo:refs/heads/main'],
			['push', '.', 'task/feat:main'], ['push', 'file:///tmp/repo', 'task/feat:main'],
			['push', '--repo=.', 'task/feat:main'], ['push', '-o', 'ci.skip', '.', 'task/feat:main'], ['push', '../.git', 'task/feat:main'],
		)
		for argv in muts:
			self.assertTrue(GitWriteCommandInspector.is_mutating_argv(argv), argv)
		safe = (['status'], ['log', '-1'], ['diff'], ['branch', '--show-current'], ['branch', '-a'], ['tag', '-l'], ['fetch', 'origin'], ['push', 'origin', 'main'])
		for argv in safe:
			self.assertFalse(GitWriteCommandInspector.is_mutating_argv(argv), argv)
		self.assertTrue(GitWriteCommandInspector.has_lease_token_injection('HARNESS_MERGER_LEASE_TOKEN=abc git merge task/feat'))
		self.assertTrue(GitWriteCommandInspector.has_lease_token_injection('$env:HARNESS_MERGER_LEASE_TOKEN="abc"; git merge task/feat'))
		self.assertTrue(GitWriteCommandInspector.has_lease_token_injection('$env:HARNESS_MERGER_LEASE_TOKEN = "abc"; git merge task/feat'))
		self.assertFalse(GitWriteCommandInspector.has_lease_token_injection('git status --short'))
		probe = f'import sys; sys.path.insert(0, {str(SCRIPTS)!r}); from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector; GitWriteCommandInspector.is_mutating_argv(["merge", "main"]); assert not any(m.startswith("Df.Harness.Git") for m in sys.modules)'
		proc = subprocess.run([sys.executable, '-I', '-c', probe], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False)
		self.assertEqual(0, proc.returncode, proc.stderr or proc.stdout)
	# @used-by :mod:`unittest`
	def test_02_pretool_and_git_shim_block_primary_mutations_and_allow_worktree(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		with tempfile.TemporaryDirectory() as td:
			primary, wt, _ = _seed_harness_repo_with_worktree(Path(td).resolve())
			gate = MainCheckoutGitMutationGate()
			blocked_cmds = (
				['merge', 'task/feat'], ['cherry-pick', 'task/feat'], ['rebase', 'task/feat'], ['reset', '--hard', 'HEAD'],
				['pull'], ['checkout', '-B', 'main'], ['switch', '-C', 'main'], ['branch', '-f', 'main'],
				['update-ref', 'refs/heads/main', 'HEAD'], ['tag', '-f', '2026-12-23'], ['fetch', 'origin', 'foo:main'], ['push', '.', 'task/feat:main'],
			)
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				for argv in blocked_cmds:
					cmd = f'git -C "{primary.as_posix()}" ' + ' '.join(argv)
					err = gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(primary)})
					self.assertIsNotNone(err, cmd)
					with self.assertRaises(ValueError, msg=str(argv)):
						GitShim(['-C', str(primary), *argv], mode='prepare', cwd=primary).run()
				self.assertIsNone(gate.check('run_command', {'CommandLine': f'git -C "{primary.as_posix()}" branch --show-current'}, {'cwd': str(primary)}))
				GitShim(['-C', str(primary), 'branch', '--show-current'], mode='prepare', cwd=primary).run()
				GitShim(['-C', str(primary), 'fetch', 'origin'], mode='prepare', cwd=primary).run()
				for argv in (['merge', 'main'], ['reset', '--soft', 'HEAD'], ['branch', '-f', 'tmp-br']):
					cmd_wt = f'git -C "{wt.as_posix()}" ' + ' '.join(argv)
					self.assertIsNone(gate.check('run_command', {'CommandLine': cmd_wt}, {'cwd': str(wt)}), cmd_wt)
					GitShim(['-C', str(wt), *argv], mode='prepare', cwd=wt).run()
	# @used-by :mod:`unittest`
	def test_03_spoofed_lease_token_rejected_while_worktree_merger_succeeds(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
		from Df.Harness.Git.WorktreeMerger import WorktreeMerger
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			primary, wt, feat_sha = _seed_harness_repo_with_worktree(base)
			leases_dir = base / 'leases'
			gate = MainCheckoutGitMutationGate()
			spoof_cmd = f'HARNESS_MERGER_LEASE_TOKEN=deadbeef git -C "{primary.as_posix()}" merge --ff-only task/feat'
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': spoof_cmd}, {'cwd': str(primary)}))
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1', 'HARNESS_MERGER_LEASE_TOKEN': 'deadbeef'}, clear=False):
				with self.assertRaises(ValueError):
					GitShim(['-C', str(primary), 'merge', '--ff-only', 'task/feat'], mode='prepare', cwd=primary).run()
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				with MainCheckoutMutationSpecification.merger_lease_scope(primary, feat_sha, leases_dir=leases_dir):
					self.assertIsNone(MainCheckoutMutationSpecification.check_argv(primary, ['-C', str(primary), 'merge', '--ff-only', 'task/feat'], is_agent=True, leases_dir=leases_dir))
					self.assertIsNone(MainCheckoutMutationSpecification.check_argv(primary, ['-C', str(primary), 'branch', '-D', 'task/feat'], is_agent=True, leases_dir=leases_dir))
					self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(primary, ['-C', str(primary), 'reset', '--hard', 'HEAD'], is_agent=True, leases_dir=leases_dir))
				self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(primary, ['-C', str(primary), 'merge', '--ff-only', 'task/feat'], is_agent=True, leases_dir=leases_dir))
				res = WorktreeMerger(primary, wt, 'task/feat', 'main', run_tests=False, push=False, remove=True, test_runs=1, test_res={'ok': True}, post_merge_fn=None, promote_snapshot=False, tag=False).merge()
				self.assertTrue(res['valid'], res)
				self.assertTrue(res['removed'], res)
				self.assertEqual(feat_sha, _git(primary, 'rev-parse', 'HEAD'))
				self.assertNotIn('task/feat', _git(primary, 'branch', '--list'))
	# @used-by :mod:`unittest`
	def test_04_registry_non_waivable_policy_and_hot_hook_startup_budget(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		self.assertIn('main_checkout_git_mutation', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertIn('main_checkout_git_mutation', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_module('main_checkout_git_mutation'))
		targets = ('scripts/Df/Harness/Command/GitWriteCommandInspector.py', 'scripts/Df/Harness/Gate/MainCheckoutGitMutationGate.py', 'scripts/Df/Harness/Gate/PreToolRegistry.py', 'scripts/Df/Harness/Gate/GateEnforcementPolicy.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
	# @used-by :mod:`unittest`
	def test_05_f02_multi_flag_and_env_override_bypasses_blocked(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		with tempfile.TemporaryDirectory() as td:
			primary, wt, _ = _seed_harness_repo_with_worktree(Path(td).resolve())
			gate = MainCheckoutGitMutationGate()
			p_git = (primary / '.git').as_posix()
			combos = (
				['--git-dir', p_git, '--work-tree', wt.as_posix(), 'reset', '--hard'],
				[f'--git-dir={p_git}', '-C', wt.as_posix(), 'update-ref', 'refs/heads/main', 'HEAD'],
				[f'--work-tree={primary.as_posix()}', '-C', wt.as_posix(), 'checkout', '-f', 'HEAD'],
				[f'-C{primary.as_posix()}', 'reset', '--hard', 'HEAD'],
			)
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				for argv in combos:
					cmd = 'git ' + ' '.join((f'"{a}"' if ' ' in a else a for a in argv))
					self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(wt)}), cmd)
					with self.assertRaises(ValueError, msg=str(argv)):
						GitShim(argv, mode='prepare', cwd=wt).run()
				env_cmd = f'GIT_DIR="{p_git}" git reset --hard'
				self.assertIsNotNone(gate.check('run_command', {'CommandLine': env_cmd}, {'cwd': str(wt)}))
				with patch.dict(os.environ, {'GIT_DIR': p_git}, clear=False):
					with self.assertRaises(ValueError):
						GitShim(['reset', '--hard'], mode='prepare', cwd=wt).run()
	# @used-by :mod:`unittest`
	def test_06_f03_f04_local_push_forms_and_benign_token_mentions(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		with tempfile.TemporaryDirectory() as td:
			primary, wt, _ = _seed_harness_repo_with_worktree(Path(td).resolve())
			gate = MainCheckoutGitMutationGate()
			file_url = 'file:///' + primary.as_posix().lstrip('/')
			pushes = (
				['-C', primary.as_posix(), 'push', '--repo=.', 'task/feat:main'],
				['-C', primary.as_posix(), 'push', '-o', 'ci.skip', '.', 'task/feat:main'],
				['-C', wt.as_posix(), 'push', primary.as_posix(), 'task/feat:main'],
				['-C', wt.as_posix(), 'push', file_url, 'task/feat:main'],
			)
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				for argv in pushes:
					cmd = 'git ' + ' '.join((f'"{a}"' if ' ' in a else a for a in argv))
					self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(wt)}), cmd)
					with self.assertRaises(ValueError, msg=str(argv)):
						GitShim(argv, mode='prepare', cwd=wt).run()
				benign = (
					'rg HARNESS_MERGER_LEASE_TOKEN scripts/',
					'git log -S HARNESS_MERGER_LEASE_TOKEN',
					'python -m unittest -k HARNESS_MERGER_LEASE_TOKEN',
					'gh issue comment 840 --body "mentions HARNESS_MERGER_LEASE_TOKEN"',
				)
				for cmd in benign:
					self.assertIsNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(wt)}), cmd)
				self.assertIsNotNone(gate.check('run_command', {'CommandLine': 'Set-Item Env:HARNESS_MERGER_LEASE_TOKEN deadbeef; git status'}, {'cwd': str(wt)}))
	# @used-by :mod:`unittest`
	def test_07_f01_f05_f06_cleanup_daily_tag_empty_sha_and_push_validator(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
		from Df.Harness.Git.PushValidator import PushValidator
		from Df.Harness.Git.RepoGate import RepoGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			primary, wt, feat_sha = _seed_harness_repo_with_worktree(base)
			p_git = (primary / '.git').as_posix()
			leases_dir = base / 'leases'
			gate = MainCheckoutGitMutationGate()
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				with MainCheckoutMutationSpecification.merger_lease_scope(primary, '', leases_dir=leases_dir):
					self.assertIsNotNone(MainCheckoutMutationSpecification.check_argv(primary, ['-C', str(primary), 'merge', '--ff-only', 'task/feat'], is_agent=True, leases_dir=leases_dir))
				with self.assertRaises(ValueError):
					PushValidator(RepoGate(wt)).validate([f'--git-dir={p_git}', 'merge', 'task/feat'], cwd=wt, agent_context=True)
				with self.assertRaises(ValueError):
					PushValidator(RepoGate(primary)).validate(['git', 'commit', '-m', 'https://github.com/dmitry-ai/harness/issues/840'], cwd=primary, agent_context=True)
				self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'git -C "{primary.as_posix()}" tag 2026-12-23 {feat_sha}'}, {'cwd': str(primary)}))
				GitShim(['-C', str(primary), 'tag', '2026-12-23', feat_sha], mode='prepare', cwd=primary).run()
				with self.assertRaises(ValueError):
					GitShim(['-C', str(primary), 'branch', '-D', 'task/feat'], mode='prepare', cwd=primary).run()
				_git(primary, 'worktree', 'remove', '--force', str(wt))
				GitShim(['-C', str(primary), 'branch', '-D', 'task/feat'], mode='prepare', cwd=primary).run()
	# @used-by :mod:`unittest`
	def test_08_r2_f01_to_f04_windows_push_gitdir_chained_c_and_pwsh_env(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		from Df.Harness.Git.PushValidator import PushValidator
		from Df.Harness.Git.RepoGate import RepoGate
		with tempfile.TemporaryDirectory() as td:
			primary, wt, _ = _seed_harness_repo_with_worktree(Path(td).resolve())
			gate = MainCheckoutGitMutationGate()
			p_git = (primary / '.git').as_posix()
			wt_gitdir = (wt / '.git').read_text(encoding='utf-8').split(':', 1)[1].strip()
			rel_wt = os.path.relpath(wt, primary).replace('\\', '/')
			rel_pri = os.path.relpath(primary, wt).replace('/', '\\')
			lh_url = 'file://localhost/' + primary.as_posix().lstrip('/')
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				for argv in (['-C', primary.as_posix(), 'push', '.\\', 'task/feat:main'], ['-C', wt.as_posix(), 'push', rel_pri, 'task/feat:main'], ['-C', wt.as_posix(), 'push', lh_url, 'task/feat:main']):
					cmd = 'git ' + ' '.join((f'"{a}"' if ' ' in a else a for a in argv))
					self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(wt)}), cmd)
					with self.assertRaises(ValueError, msg=str(argv)):
						GitShim(argv, mode='prepare', cwd=wt).run()
				for cmd in (f'Set-Item Env:GIT_DIR "{p_git}"; git reset --hard', f'$env:GIT_DIR="{p_git}"; & {{ git reset --hard }}', f'export GIT_DIR="{p_git}"; (git reset --hard)', 'Set-Content Env:\\HARNESS_MERGER_LEASE_TOKEN abc; git status', '${env:HARNESS_MERGER_LEASE_TOKEN} = "abc"; git status'):
					self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(wt)}), cmd)
				GitShim([f'-C{wt.as_posix()}', 'commit', '-m', 'https://github.com/dmitry-ai/harness/issues/840'], mode='prepare', cwd=primary).run()
				PushValidator(RepoGate(primary)).validate(['-C', str(wt), 'commit', '-m', 'https://github.com/dmitry-ai/harness/issues/840'], cwd=primary, agent_context=True)
				GitShim(['-C', str(primary), '-C', rel_wt, 'reset', '--soft', 'HEAD'], mode='prepare', cwd=primary).run()
				GitShim(['--git-dir', wt_gitdir, 'reset', '--soft', 'HEAD'], mode='prepare', cwd=wt).run()
	# @used-by :mod:`unittest`
	def test_09_27_mutating_subcommands_and_intra_command_cd_tracking(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			primary, wt, _ = _seed_harness_repo_with_worktree(base)
			gate = MainCheckoutGitMutationGate()
			self.assertEqual(27, len(GitWriteCommandInspector.ROUTED_MUTATING_SUBCOMMANDS))
			extra_muts = (['add', '.'], ['am', 'p.patch'], ['apply', 'p.patch'], ['checkout-index', '-a'], ['clean', '-fd'], ['mv', 'a', 'b'], ['read-tree', 'HEAD'], ['restore', '.'], ['revert', 'HEAD'], ['rm', 'a'], ['stash'], ['stash', 'drop'], ['symbolic-ref', 'HEAD', 'refs/heads/main'], ['symbolic-ref', '-d', 'HEAD'], ['update-index', '--refresh'])
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				for argv in extra_muts:
					self.assertTrue(GitWriteCommandInspector.is_mutating_argv(argv), argv)
					with self.assertRaises(ValueError, msg=str(argv)):
						GitShim(['-C', str(primary), *argv], mode='prepare', cwd=primary).run()
				for safe in (['stash', 'list'], ['stash', 'show'], ['symbolic-ref', 'HEAD']):
					self.assertFalse(GitWriteCommandInspector.is_mutating_argv(safe), safe)
					GitShim(['-C', str(primary), *safe], mode='prepare', cwd=primary).run()
				for cmd in (f'cd "{primary.as_posix()}"; git branch -D task/feat', f'Set-Location "{primary.as_posix()}"; git reset --hard', f'pushd "{primary.as_posix()}" && git restore .'):
					self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(base)}), cmd)
				self.assertIsNone(gate.check('run_command', {'CommandLine': f'pushd "{primary.as_posix()}"; popd; cd "{wt.as_posix()}"; git reset --soft HEAD'}, {'cwd': str(base)}))
	# @used-by :mod:`unittest`
	def test_10_f01_to_f06_stash_symref_post_c_gitdir_push_and_cd_flags(self) -> None:
		from Df.Harness.Cli.GitShim import GitShim
		from Df.Harness.Gate.MainCheckoutGitMutationGate import MainCheckoutGitMutationGate
		from Df.Harness.Git.PushValidator import PushValidator
		from Df.Harness.Git.RepoGate import RepoGate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			primary, wt, _ = _seed_harness_repo_with_worktree(base)
			gate = MainCheckoutGitMutationGate()
			rel_pri_from_base = os.path.relpath(primary, base).replace('\\', '/')
			rel_git_from_wt_scripts = os.path.relpath(primary / '.git', wt / 'scripts').replace('\\', '/')
			with patch.dict(os.environ, {'ANTIGRAVITY_AGENT': '1'}, clear=False):
				for argv in (['-C', primary.as_posix(), 'stash', '-m', 'list'], ['-C', primary.as_posix(), 'stash', '--', 'list'], ['-C', primary.as_posix(), 'symbolic-ref', '-qd', 'HEAD'], ['-C', wt.as_posix(), 'push', '--recurse-submodules', 'no', primary.as_posix(), 'HEAD:main']):
					cmd = 'git ' + ' '.join((f'"{a}"' if ' ' in a else a for a in argv))
					self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(wt)}), cmd)
					with self.assertRaises(ValueError, msg=str(argv)):
						GitShim(argv, mode='prepare', cwd=wt).run()
				self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'git push "{rel_pri_from_base}" HEAD:main'}, {'cwd': str(base)}))
				with self.assertRaises(ValueError):
					GitShim(['push', rel_pri_from_base, 'HEAD:main'], mode='prepare', cwd=base).run()
				self.assertIsNotNone(gate.check('run_command', {'CommandLine': f'git --git-dir="{rel_git_from_wt_scripts}" -C scripts reset --hard'}, {'cwd': str(wt)}))
				with self.assertRaises(ValueError):
					GitShim([f'--git-dir={rel_git_from_wt_scripts}', '-C', 'scripts', 'reset', '--hard'], mode='prepare', cwd=wt).run()
				with self.assertRaises(ValueError):
					PushValidator(RepoGate(wt)).validate(['git', 'commit', '--no-verify', '-m', 'https://github.com/dmitry-ai/harness/issues/840'], cwd=wt, agent_context=True)
				for cmd in (f'Set-Location -Path:"{primary.as_posix()}"; git reset --hard', f'cd /d "{primary.as_posix()}" && git reset --hard'):
					self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}, {'cwd': str(base)}), cmd)
if '__main__' == __name__:
	unittest.main()