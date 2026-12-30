# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import os
import tempfile
import unittest
# 2026-12-30
# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
# https://github.com/dmitry-ai/harness/issues/1427
class T192(unittest.TestCase):
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
		with tempfile.TemporaryDirectory() as td:
			target = Path(td) / 'a.txt'
			target.write_bytes(b'hello')
			calls: list[int] = []
			with mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=calls.append):
				self.assertTrue(WorktreeFsyncer.fsync_file(target))
			self.assertEqual(1, len(calls))
			self.assertFalse(WorktreeFsyncer.fsync_file(Path(td) / 'missing.txt'))
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td)
			(repo / 'keep.py').write_bytes(b'x = 1\n')
			seen: list[Path] = []
			with mock.patch('Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer._git_diff_names', return_value=b'keep.py\x00gone.py\x00'), mock.patch('Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer.fsync_file', side_effect=lambda p: seen.append(p) or True):
				count = WorktreeFsyncer.fsync_diff_range(repo, 'aaa', 'bbb')
			self.assertEqual(1, count)
			self.assertEqual([(repo / 'keep.py').resolve()], [p.resolve() for p in seen])
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td)
			with mock.patch.object(WorktreeFsyncer, 'fsync_diff_range', return_value=2) as m_diff:
				self.assertEqual(2, WorktreeFsyncer.fsync_post_hook(repo, 'post-merge', ()))
				m_diff.assert_called_once_with(repo, 'ORIG_HEAD', 'HEAD')
			with mock.patch.object(WorktreeFsyncer, 'fsync_diff_range', return_value=1) as m_diff:
				self.assertEqual(1, WorktreeFsyncer.fsync_post_hook(repo, 'post-checkout', ('1111', '2222', '1')))
				m_diff.assert_called_once_with(repo, '1111', '2222')
			with mock.patch.object(WorktreeFsyncer, 'fsync_diff_range', return_value=1) as m_diff:
				self.assertEqual(0, WorktreeFsyncer.fsync_post_hook(repo, 'post-checkout', ('1111', '2222', '0')))
				m_diff.assert_not_called()
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		from Df.Harness.Git.HookRunner import HookRunner
		with tempfile.TemporaryDirectory() as td:
			gate = SimpleNamespace(root=Path(td))
			with mock.patch('Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer.fsync_post_hook', return_value=1) as m_hook:
				self.assertEqual(0, HookRunner(gate).run('post-merge', (), agent_context=False))
				self.assertEqual(0, HookRunner(gate).run('post-checkout', ('aaa', 'bbb', '1'), agent_context=False))
			self.assertEqual(2, m_hook.call_count)
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		from Df.Harness.Git.WorktreeMerger import WorktreeMerger
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td)
			git_ok = SimpleNamespace(returncode=0, stdout='', stderr='')
			with mock.patch('Df.Harness.Git.WorktreeMerger.RepoGate.git', side_effect=[b'oldsha\n', b'newsha\n', b'newsha\n']), mock.patch('Df.Harness.Git.WorktreeMerger.MainCheckoutMutationSpecification.merger_lease_scope'), mock.patch('Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer.fsync_diff_range', return_value=1) as m_fsync:
				merger = WorktreeMerger(repo, repo / 'wt', 'task/x', 'main', run_tests=False, push=False, remove=False, test_runs=0, test_res=None, post_merge_fn=None, promote_snapshot=False, git_exec_fn=lambda *a, **kw: git_ok)
				res = merger.merge()
			self.assertTrue(res['valid'])
			m_fsync.assert_called_once_with(repo, 'oldsha', 'HEAD')
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		from Df.Harness.lib.runtime_snapshot_ops import GIT_HOOK_NAMES, dfh_deploy_git_hooks
		self.assertIn('post-merge', GIT_HOOK_NAMES)
		self.assertIn('post-checkout', GIT_HOOK_NAMES)
		with tempfile.TemporaryDirectory() as td:
			gh_dir = dfh_deploy_git_hooks(Path(td) / 'store', Path(td) / 'primary')
			self.assertTrue((gh_dir / 'post-merge').is_file())
			self.assertTrue((gh_dir / 'post-checkout').is_file())
	# 2026-12-30
	# "Flush Git working-tree files after merges and checkouts via WorktreeFsyncer":
	# https://github.com/dmitry-ai/harness/issues/1427
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
		with tempfile.TemporaryDirectory() as td:
			ok = SimpleNamespace(returncode=0, stdout=b'a.py\x00')
			with mock.patch('Df.Harness.Git.WorktreeFsyncer.SystemGitResolver.resolve', return_value='git'), mock.patch('Df.Harness.Git.WorktreeFsyncer.subprocess.run', return_value=ok) as m_run:
				self.assertEqual(b'a.py\x00', WorktreeFsyncer._git_diff_names(Path(td), 'a', 'b'))
			self.assertIn('--no-optional-locks', m_run.call_args[0][0])