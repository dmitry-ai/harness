# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Stage runtime snapshot before ff-merge and unify launcher watchdog":
# https://github.com/dmitry-ai/harness/issues/801
from __future__ import annotations
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (REPO_ROOT / 'scripts', REPO_ROOT / 'tests'):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
from test_runtime_snapshot import _git, _seed_harness_git_repo
class AtomicSnapshotAndWatchdogTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_worktree_merger_preserves_main_head_on_canary_failure(self) -> None:
		from Df.Harness.Git.WorktreeMerger import WorktreeMerger
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		from agent_tools.worktree_flow import worktree_begin
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_harness_git_repo(root)
			store = root / 'store'
			ok1 = promote_runtime_snapshot(repo, store_dir=store)
			self.assertTrue(ok1['valid'], ok1)
			main_before = _git(repo, 'rev-parse', 'refs/heads/main')
			wt_info = worktree_begin(repo, 'bad-snap', worktrees_dir=root / 'wts')
			wt = Path(wt_info['worktree'])
			(wt / 'scripts/check_markdown_slop.py').write_text('def broken(:\n\tpass\n', encoding='utf-8')
			_git(wt, 'add', 'scripts/check_markdown_slop.py')
			_git(wt, 'commit', '-m', 'broken script')
			res = WorktreeMerger(repo, wt, wt_info['branch'], 'main', run_tests=False, push=False, remove=False, test_runs=0, test_res=None, post_merge_fn=None, promote_snapshot=True, snapshot_store=store).merge()
			self.assertFalse(res['valid'], res)
			self.assertEqual('snapshot_promote', res.get('stage'))
			self.assertEqual(main_before, _git(repo, 'rev-parse', 'refs/heads/main'))
			ptr = json.loads((store / 'current.json').read_text(encoding='utf-8'))
			self.assertEqual(main_before, ptr['current'])
	# @used-by :mod:`unittest`
	def test_02_snapshot_excludes_shim_keeps_pyc_and_defaults_keep_two(self) -> None:
		from Df.Harness.lib import cli_registry_defs
		from Df.Harness.lib.runtime_snapshot_ops import DEFAULT_KEEP_RELEASES
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		self.assertEqual(2, DEFAULT_KEEP_RELEASES)
		cli_registry_defs._register_builtins('core')
		spec = cli_registry_defs.REGISTRY['runtime-promote']
		keep_arg = next((opts for names, opts in spec['specs'] if '--keep' == names or (isinstance(names, tuple) and '--keep' in names)), None)
		self.assertIsNotNone(keep_arg)
		self.assertEqual(2, keep_arg['default'])
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = _seed_harness_git_repo(root)
			(repo / 'scripts/shim').mkdir(parents=True, exist_ok=True)
			(repo / 'scripts/shim/git.cmd').write_text('@echo off\n', encoding='utf-8')
			_git(repo, 'add', 'scripts/shim/git.cmd')
			_git(repo, 'commit', '-m', 'add shim')
			store = root / 'store'
			shas = []
			for i in range(4):
				(repo / f'scripts/step_{i}.py').write_text(f'V = {i}\n', encoding='utf-8')
				_git(repo, 'add', f'scripts/step_{i}.py')
				_git(repo, 'commit', '-m', f'step {i}')
				res = promote_runtime_snapshot(repo, store_dir=store)
				self.assertTrue(res['valid'], res)
				shas.append(res['commit_sha'])
			rel_dir = store / 'releases' / shas[-1]
			self.assertFalse((rel_dir / 'scripts/shim').exists())
			self.assertTrue(any((rel_dir / 'scripts').rglob('*.pyc')))
			remaining = {p.name for p in (store / 'releases').iterdir() if p.is_dir()}
			self.assertEqual({shas[-1], shas[-2]}, remaining)
	# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
	# @used-by :mod:`unittest`
	def test_03_launcher_watchdog_single_10s_budget_no_lkg_spawn_on_timeout(self) -> None:
		from Df.Harness.lib.runtime_launcher_templates import RUNNER_COMMON
		from test_hook_runner_watchdog import _seed_two_releases
		self.assertIn("'check_rules_and_server_gate.py': 25.0", RUNNER_COMMON)
		self.assertIn("'check_markdown_slop.py': 25.0", RUNNER_COMMON)
		self.assertIn("'check_pre_invocation.py': 25.0", RUNNER_COMMON)
		self.assertIn("'check_stop_gate.py': 25.0", RUNNER_COMMON)
		self.assertNotIn('import subprocess', RUNNER_COMMON)
		self.assertNotIn('_CHILD_RUNPY', RUNNER_COMMON)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, store, runner, sha1, sha2 = _seed_two_releases(base)
			lkg_marker = base / 'lkg_ran.txt'
			lkg_code = f'import json, pathlib, sys\nsys.stdin.read()\npathlib.Path({str(lkg_marker)!r}).write_text("ran", encoding="utf-8")\nsys.stdout.write(json.dumps({{"decision": "allow", "lkg": True}}))\n'
			(store / 'releases' / sha1 / 'scripts/check_markdown_slop.py').write_text(lkg_code, encoding='utf-8')
			(store / 'releases' / sha2 / 'scripts/check_markdown_slop.py').write_text('import time\ntime.sleep(2.0)\n', encoding='utf-8')
			env = {**os.environ, 'HARNESS_HOOK_WATCHDOG_SECONDS': '0.15'}
			t_proc = subprocess.run([sys.executable, str(runner), 'check_markdown_slop.py'], input='{}', text=True, encoding='utf-8', capture_output=True, env=env, timeout=10, check=False)
			# 2026-12-22 "Implement event-typed fail-closed watchdog timeout policy in hook runner": https://github.com/dmitry-ai/harness/issues/837
			self.assertEqual(0, t_proc.returncode, t_proc.stderr)
			self.assertEqual('deny', json.loads(t_proc.stdout)['decision'])
			self.assertFalse(lkg_marker.exists(), 'TimeoutError must not spawn secondary prev_sha subprocess')
			self.assertIn('TimeoutError', (store / 'fallback.log').read_text(encoding='utf-8'))
			(store / 'releases' / sha2 / 'scripts/check_markdown_slop.py').write_text('raise RuntimeError("boom")\n', encoding='utf-8')
			c_proc = subprocess.run([sys.executable, str(runner), 'check_markdown_slop.py'], input='{}', text=True, encoding='utf-8', capture_output=True, env=env, timeout=10, check=False)
			self.assertEqual(0, c_proc.returncode, c_proc.stderr)
			self.assertTrue(lkg_marker.exists(), 'Immediate Exception must still fall back to prev_sha LKG')
			self.assertTrue(json.loads(c_proc.stdout)['lkg'])
	# @used-by :mod:`unittest`
	def test_04_batch_worktree_lander_preserves_main_head_on_canary_failure(self) -> None:
		from agent_tools.runtime_snapshot import promote_runtime_snapshot
		from agent_tools.worktree_flow import worktree_begin, worktree_land_batch
		from git_fixture_cache import clone_template_git_repo
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'proj/\u2c0f/\u227b/\u2655/\u26ef'
			clone_template_git_repo(repo)
			(repo / 'scripts').mkdir(parents=True, exist_ok=True)
			(repo / 'paths.json').write_text('{}', encoding='utf-8')
			(repo / 'runtime.json').write_text('{}', encoding='utf-8')
			for ep in ('check_markdown_slop.py', 'check_rules_and_server_gate.py', 'check_pre_invocation.py', 'check_stop_gate.py', 'git_shim.py'):
				(repo / 'scripts' / ep).write_text('OK = 1\n', encoding='utf-8')
			_git(repo, 'add', '.')
			_git(repo, 'commit', '-m', 'init')
			store = root / 'store'
			ok1 = promote_runtime_snapshot(repo, store_dir=store)
			self.assertTrue(ok1['valid'], ok1)
			main_before = _git(repo, 'rev-parse', 'refs/heads/main')
			wt1 = Path(worktree_begin(repo, 'batch-ok', worktrees_dir=root / 'wts')['worktree'])
			(wt1 / 'scripts/good_mod.py').write_text('OK = 1\n', encoding='utf-8')
			_git(wt1, 'add', 'scripts/good_mod.py')
			_git(wt1, 'commit', '-m', 'good')
			wt2 = Path(worktree_begin(repo, 'batch-bad', worktrees_dir=root / 'wts')['worktree'])
			(wt2 / 'scripts/check_markdown_slop.py').write_text("raise RuntimeError('canary boom')\n", encoding='utf-8')
			_git(wt2, 'add', 'scripts/check_markdown_slop.py')
			_git(wt2, 'commit', '-m', 'bad canary')
			res = worktree_land_batch([wt1, wt2], run_tests=False, no_tests_reason='Testing pre-FF snapshot staging failure in BatchWorktreeLander without full suite', push=False, remove=False, leases_dir=root / 'leases', promote_snapshot=True, snapshot_store=store)
			self.assertFalse(res['valid'], res)
			self.assertEqual('snapshot_promote', res.get('stage'))
			self.assertEqual(main_before, _git(repo, 'rev-parse', 'refs/heads/main'))
if '__main__' == __name__:
	unittest.main()