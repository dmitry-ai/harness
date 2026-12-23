# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Implement tree-addressed Phase1VerificationCache preserving TDD-FULL-GATE receipts (WT-5)":
# https://github.com/dmitry-ai/harness/issues/841
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import subprocess
import sys
import tempfile
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :func:`_seed_repo_and_worktree()`
# @used-by :meth:`Phase1VerificationCacheTests.test_01_single_lander_phase2_retry_hits_cache_and_records_receipt()`
# @used-by :meth:`Phase1VerificationCacheTests.test_02_batch_lander_phase2_retry_hits_cache_across_new_commit_sha()`
# @used-by :meth:`Phase1VerificationCacheTests.test_03_invalidation_on_tree_or_plan_change_and_dirty_worktree()`
def _git(repo: Path, *args: str) -> str:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return (proc.stdout or '').strip()
# @used-by :meth:`Phase1VerificationCacheTests.test_01_single_lander_phase2_retry_hits_cache_and_records_receipt()`
# @used-by :meth:`Phase1VerificationCacheTests.test_02_batch_lander_phase2_retry_hits_cache_across_new_commit_sha()`
# @used-by :meth:`Phase1VerificationCacheTests.test_03_invalidation_on_tree_or_plan_change_and_dirty_worktree()`
def _seed_repo_and_worktree(base: Path, *, branches: tuple[str, ...]=('task/feat-a',)) -> tuple[Path, list[Path]]:
	repo = base / 'repo'
	(repo / 'scripts').mkdir(parents=True)
	(repo / 'tests').mkdir(parents=True)
	(repo / 'scripts/app.py').write_text('def f() -> int:\n\treturn 1\n', encoding='utf-8')
	(repo / 'tests/test_app.py').write_text('import unittest\nclass T(unittest.TestCase):\n\tdef test_ok(self):\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
	_git(repo, 'init', '-b', 'main')
	_git(repo, 'config', 'user.email', 'test@example.com')
	_git(repo, 'config', 'user.name', 'Test')
	_git(repo, 'add', '.')
	_git(repo, 'commit', '--no-verify', '-m', 'init')
	wts: list[Path] = []
	for idx, br in enumerate(branches, start=1):
		wt = base / f'wt-{idx}'
		_git(repo, 'worktree', 'add', '-b', br, str(wt), 'main')
		(wt / f'scripts/mod_{idx}.py').write_text(f'VAL_{idx} = {idx}\n', encoding='utf-8')
		_git(wt, 'add', f'scripts/mod_{idx}.py')
		_git(wt, 'commit', '--no-verify', '-m', f'feat {idx}')
		wts.append(wt)
	return (repo, wts)
class Phase1VerificationCacheTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_single_lander_phase2_retry_hits_cache_and_records_receipt(self) -> None:
		from Df.Harness.Git.WorktreeLander import WorktreeLander
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, (wt,) = _seed_repo_and_worktree(base)
			(base / '\ua616/data/turns').mkdir(parents=True)
			calls: list[int] = []
			# @used-by :meth:`Phase1VerificationCacheTests.test_01_single_lander_phase2_retry_hits_cache_and_records_receipt()`
			def _fake_tests(*_a, **_kw) -> dict:
				calls.append(1)
				return {'ok': True, 'total_tests': 42, 'passed_modules': 1, 'total_modules': 1}
			phase2_calls: list[int] = []
			# @used-by :meth:`Phase1VerificationCacheTests.test_01_single_lander_phase2_retry_hits_cache_and_records_receipt()`
			def _post_merge(_r: Path) -> None:
				phase2_calls.append(1)
			# @used-by :meth:`Phase1VerificationCacheTests.test_01_single_lander_phase2_retry_hits_cache_and_records_receipt()`
			def _health_fail_once(_r: Path) -> dict:
				return {'ok': False, 'error': 'simulated phase2 failure'} if 1 == len(phase2_calls) else {'ok': True}
			cfg = {'target_branch': 'main', 'run_tests': True, 'workers': 2, 'no_tests_reason': None, 'push': False, 'remove': False, 'owner': 'o1', 'leases_dir': base / 'leases', 'wait_timeout': 5.0, 'post_merge_fn': _post_merge, 'promote_snapshot': False, 'snapshot_store': None, 'tag': False, 'health_fn': _health_fail_once}
			with patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=_fake_tests), patch('Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record') as rec_mock:
				r1 = WorktreeLander(repo, wt, 'task/feat-a', cfg).land()
				self.assertFalse(r1['valid'], r1)
				self.assertEqual(1, len(calls))
				_git(repo, 'reset', '--hard', 'HEAD~1')
				r2 = WorktreeLander(repo, wt, 'task/feat-a', cfg).land()
				self.assertTrue(r2['valid'], r2)
				self.assertEqual(1, len(calls))
				self.assertGreaterEqual(int(r2['test_runs']), 1)
				self.assertTrue((r2.get('test_result') or {}).get('phase1_cached'))
				rec_mock.assert_called_once()
				self.assertEqual('worktree_land', rec_mock.call_args.args[0])
				self.assertTrue(rec_mock.call_args.args[1]['phase1_cached'])
	# @used-by :mod:`unittest`
	def test_02_batch_lander_phase2_retry_hits_cache_across_new_commit_sha(self) -> None:
		from Df.Harness.Git.BatchWorktreeLander import BatchWorktreeLander
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wts = _seed_repo_and_worktree(base, branches=('task/b1', 'task/b2'))
			calls: list[int] = []
			# @used-by :meth:`Phase1VerificationCacheTests.test_02_batch_lander_phase2_retry_hits_cache_across_new_commit_sha()`
			def _fake_tests(*_a, **_kw) -> dict:
				calls.append(1)
				return {'ok': True, 'total_tests': 15, 'passed_modules': 1, 'total_modules': 1}
			fail_flag = {'fail': True}
			# @used-by :meth:`Phase1VerificationCacheTests.test_02_batch_lander_phase2_retry_hits_cache_across_new_commit_sha()`
			def _health(_r: Path) -> dict:
				if fail_flag['fail']:
					fail_flag['fail'] = False
					r = {'ok': False, 'error': 'simulated batch phase2 failure'}
				else:
					r = {'ok': True}
				return r
			cfg = {'target_branch': 'main', 'run_tests': True, 'workers': 2, 'no_tests_reason': None, 'push': False, 'remove': False, 'owner': 'b1', 'leases_dir': base / 'leases', 'wait_timeout': 5.0, 'post_merge_fn': None, 'promote_snapshot': False, 'snapshot_store': None, 'tag': False, 'worktrees_dir': base / 'staging-wts', 'health_fn': _health}
			with patch('agent_tools.parallel_runner.run_parallel_tests', side_effect=_fake_tests), patch('Df.Harness.Tdd.Enforcement.Enforcement.verify_worktree_land_parity', return_value={'verified': True, 'violations': []}), patch('agent_tools.doc5_replay_audit.verify_worktree_answer_gate_corpus', return_value={'valid': True}), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.record') as rec_mock:
				b1 = BatchWorktreeLander(wts, cfg).land()
				self.assertFalse(b1['valid'], b1)
				self.assertEqual(1, len(calls))
				_git(repo, 'reset', '--hard', 'HEAD~2')
				_git(wts[0], 'commit', '--amend', '--no-verify', '-m', 'amended message same tree')
				b2 = BatchWorktreeLander(wts, cfg).land()
				self.assertTrue(b2['valid'], b2)
				self.assertEqual(1, len(calls))
				self.assertGreaterEqual(int(b2['test_runs']), 1)
				self.assertTrue((b2.get('test_result') or {}).get('phase1_cached'))
				self.assertEqual(2, rec_mock.call_count)
	# @used-by :mod:`unittest`
	def test_03_invalidation_on_tree_or_plan_change_and_dirty_worktree(self) -> None:
		from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
		from agent_tools.tdd.diff_executability import resolve_land_test_plan
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, (wt,) = _seed_repo_and_worktree(base)
			cache = Phase1VerificationCache(repo)
			plan_a = resolve_land_test_plan(wt, 'main', run_tests=True, no_tests_reason=None, project_root=repo)
			k1 = cache.compute_key(wt, 'main', plan_a)
			self.assertIsNotNone(k1)
			self.assertTrue(cache.store(k1, 1, {'ok': True, 'total_tests': 10}))
			self.assertEqual('', _git(repo, 'status', '--porcelain'))
			self.assertIsNotNone(cache.lookup(k1))
			plan_alt = {**plan_a, 'diff_info': {**plan_a['diff_info'], 'classification': 'non_executable'}, 'should_run_tests': False, 'test_skip_reason': 'override'}
			self.assertNotEqual(k1, cache.compute_key(wt, 'main', plan_alt))
			(wt / 'scripts/mod_1.py').write_text('VAL_1 = 999\n', encoding='utf-8')
			self.assertIsNone(cache.compute_key(wt, 'main', plan_a))
			_git(wt, 'add', 'scripts/mod_1.py')
			_git(wt, 'commit', '--no-verify', '-m', 'change 1 byte')
			k2 = cache.compute_key(wt, 'main', plan_a)
			self.assertNotEqual(k1, k2)
			self.assertIsNone(cache.lookup(k2))
			(repo / 'scripts/app.py').write_text('def f() -> int:\n\treturn 2\n', encoding='utf-8')
			_git(repo, 'add', 'scripts/app.py')
			_git(repo, 'commit', '--no-verify', '-m', 'main changed')
			self.assertNotEqual(k2, cache.compute_key(wt, 'main', plan_a))
	# @used-by :mod:`unittest`
	def test_04_lru_32_entry_rotation_ttl_expiry_and_fail_closed_corruption(self) -> None:
		from Df.Harness.Git.Phase1VerificationCache import Phase1VerificationCache
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			cdir = base / 'land-cache'
			cache = Phase1VerificationCache(base, cache_dir=cdir, max_entries=32, ttl_seconds=60.0)
			for i in range(35):
				cache.store(f'key-{i:03d}', 1, {'ok': True, 'total_tests': i + 1})
				if 0 == i:
					time.sleep(0.01)
			self.assertLessEqual(len(sorted(cdir.glob('*.json'))), 32)
			self.assertIsNone(cache.lookup('key-000'))
			self.assertIsNotNone(cache.lookup('key-034'))
			expired = Phase1VerificationCache(base, cache_dir=cdir, max_entries=32, ttl_seconds=0.001)
			time.sleep(0.02)
			self.assertIsNone(expired.lookup('key-034'))
			(cdir / 'corrupt.json').write_text('{bad json', encoding='utf-8')
			(cdir / 'bad-ts.json').write_text('{"schema_version":1,"key":"bad-ts","stored_at":"oops","last_used_at":null,"test_runs":1,"test_result":{"ok":true}}', encoding='utf-8')
			(cdir / 'nan-ts.json').write_text('{"schema_version":1,"key":"nan-ts","stored_at":NaN,"test_runs":1,"test_result":{"ok":true}}', encoding='utf-8')
			self.assertIsNone(cache.lookup('corrupt'))
			self.assertIsNone(cache.lookup('bad-ts'))
			self.assertIsNone(cache.lookup('nan-ts'))
			self.assertTrue(cache.store('after-corrupt', 1, {'ok': True, 'total_tests': 5}))
			self.assertFalse(cache.store('fail-run', 1, {'ok': False, 'total_tests': 1}))
			self.assertFalse(cache.store('zero-runs', 0, {'ok': True, 'total_tests': 1}))
if '__main__' == __name__:
	unittest.main()