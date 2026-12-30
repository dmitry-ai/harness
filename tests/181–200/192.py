# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
import io
import os
import tarfile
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
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
		state: dict[str, str] = {}
		# 2026-12-30
		# "Configure global Git core.fsync durability settings during host install-global":
		# https://github.com/dmitry-ai/harness/issues/1430
		# @used-by :meth:`T192.t8()`
		def fake_run(cmd, **_kw):
			key = cmd[-1] if '--get' in cmd else cmd[-2]
			if '--get' in cmd:
				val = state.get(key)
				r = SimpleNamespace(returncode=0 if None is not val else 1, stdout=f'{val}\n' if None is not val else '', stderr='')
			else:
				state[key] = cmd[-1]
				r = SimpleNamespace(returncode=0, stdout='', stderr='')
			return r
		with mock.patch('Df.Harness.Git.WorktreeFsyncer.SystemGitResolver.resolve', return_value='git'), mock.patch('Df.Harness.Git.WorktreeFsyncer.subprocess.run', side_effect=fake_run):
			self.assertFalse(WorktreeFsyncer.ensure_global_git_fsync(check=True)['valid'])
			res = WorktreeFsyncer.ensure_global_git_fsync(check=False)
			self.assertTrue(res['valid'])
			self.assertEqual({'core.fsync': 'all', 'core.fsyncMethod': 'fsync'}, state)
			self.assertTrue(WorktreeFsyncer.ensure_global_git_fsync(check=True)['valid'])
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		from agent_tools import git_ignore
		with tempfile.TemporaryDirectory() as td:
			prim = Path(td)
			with mock.patch('agent_tools.runtime_snapshot.finalize_native_install', side_effect=lambda res, *_a, **_kw: res):
				out = git_ignore.finalize_install_result({'valid': True, 'issues': [], 'written': []}, [], [], prim, check=True)
			self.assertTrue(out['git_fsync']['skipped'])
			with mock.patch.object(git_ignore, '_is_canonical_primary', return_value=True), mock.patch.object(git_ignore, 'resolve_managed_git_ignore_target', return_value=None), mock.patch.object(git_ignore, 'sync_meta_project_git_ignores', return_value={'valid': True, 'written': [], 'issues': []}), mock.patch('Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer.ensure_global_git_fsync', return_value={'valid': True, 'changed': False, 'issues': []}) as m_fsync, mock.patch('agent_tools.runtime_snapshot.finalize_native_install', side_effect=lambda res, *_a, **_kw: res):
				out2 = git_ignore.finalize_install_result({'valid': True, 'issues': [], 'written': []}, [], [], prim, check=True)
			self.assertTrue(out2['valid'])
			m_fsync.assert_called_once_with(check=True)
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
		from agent_tools import git_ignore
		seen_cmds: list[list[str]] = []
		# 2026-12-30
		# "Configure global Git core.fsync durability settings during host install-global":
		# https://github.com/dmitry-ai/harness/issues/1430
		# @used-by :meth:`T192.t10()`
		def fake_err(cmd, **_kw):
			seen_cmds.append(list(cmd))
			return SimpleNamespace(returncode=128, stdout='', stderr='bad config')
		with mock.patch('Df.Harness.Git.WorktreeFsyncer.SystemGitResolver.resolve', return_value='git'), mock.patch('Df.Harness.Git.WorktreeFsyncer.subprocess.run', side_effect=fake_err):
			err_res = WorktreeFsyncer.ensure_global_git_fsync(check=True)
		self.assertFalse(err_res['valid'])
		self.assertEqual('~/.gitconfig', err_res['issues'][0]['file'])
		self.assertIn('bad config', err_res['issues'][0]['message'])
		with tempfile.TemporaryDirectory() as td, mock.patch.object(git_ignore, '_is_canonical_primary', return_value=True), mock.patch.object(git_ignore, 'resolve_managed_git_ignore_target', return_value=None), mock.patch.object(git_ignore, 'sync_meta_project_git_ignores', return_value={'valid': True, 'written': [], 'issues': []}), mock.patch('Df.Harness.Git.WorktreeFsyncer.WorktreeFsyncer.ensure_global_git_fsync', return_value=err_res), mock.patch('agent_tools.runtime_snapshot.finalize_native_install', side_effect=lambda res, *_a, **_kw: res):
			out = git_ignore.finalize_install_result({'valid': True, 'issues': [], 'written': []}, [], [], Path(td), check=True)
		self.assertFalse(out['valid'])
		self.assertEqual('~/.gitconfig', out['issues'][0]['file'])
	# 2026-12-30
	# "Configure global Git core.fsync durability settings during host install-global":
	# https://github.com/dmitry-ai/harness/issues/1430
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t11(self) -> None:
		from Df.Harness.Git.WorktreeFsyncer import WorktreeFsyncer
		cmds: list[list[str]] = []
		# 2026-12-30
		# "Configure global Git core.fsync durability settings during host install-global":
		# https://github.com/dmitry-ai/harness/issues/1430
		# @used-by :meth:`T192.t11()`
		def fake_run(cmd, **_kw):
			cmds.append(list(cmd))
			return SimpleNamespace(returncode=1 if '--get' in cmd else 0, stdout='', stderr='')
		with mock.patch('Df.Harness.Git.WorktreeFsyncer.SystemGitResolver.resolve', return_value='git'), mock.patch('Df.Harness.Git.WorktreeFsyncer.subprocess.run', side_effect=fake_run):
			res = WorktreeFsyncer.ensure_global_git_fsync(check=False)
		self.assertTrue(res['valid'])
		self.assertTrue(all('--replace-all' in c for c in cmds if '--get' not in c))
	# 2026-12-30
	# "Fsync extracted runtime snapshot release files in dfh_safe_extract_tar":
	# https://github.com/dmitry-ai/harness/issues/1435
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t12(self) -> None:
		from Df.Harness.lib.runtime_snapshot_ops import dfh_safe_extract_tar
		buf = io.BytesIO()
		with tarfile.open(fileobj=buf, mode='w:') as tf:
			data = b'{"ok":true}\n'
			info = tarfile.TarInfo('paths.json')
			info.size = len(data)
			tf.addfile(info, io.BytesIO(data))
		buf.seek(0)
		calls: list[int] = []
		with tempfile.TemporaryDirectory() as td, tarfile.open(fileobj=buf, mode='r:') as tf, mock.patch.dict(os.environ, {'HARNESS_TEST_NO_FSYNC': '0'}, clear=False), mock.patch('os.fsync', side_effect=calls.append):
			dfh_safe_extract_tar(tf, Path(td))
			self.assertEqual(b'{"ok":true}\n', (Path(td) / 'paths.json').read_bytes())
		self.assertEqual(1, len(calls))